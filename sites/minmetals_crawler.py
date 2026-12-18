"""中国五矿集团供应链管理平台抓取。

列表接口：
- 采购信息：``POST /open/homepage/cgxj/by-lx-page``（lx=CGGG/CGJG/CQGG）
- 招标信息：``POST /open/homepage/zbs/by-lx-page``（lx=ZBGG/ZBJG/ZBGS/ZGYS/CQGG）

返回 ``{currPage, list, num, numPerPage, pageNum, ...}``；``numPerPage`` 固定 50，
``pageNum`` 恒为 0，因此翻页终止条件为「返回空列表或不足一页」。

平台 WAF 对连续请求较敏感，默认请求间隔 6 秒，异常时退避重试。
"""

from __future__ import annotations

import time
from typing import Iterable

import requests

from records import TenderRecord, classify_title
from sites.minmetals_crypto import BASE, MinmetalsCrypto
from sites.registry import SiteConfig

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

# 业务类型（中文） -> (接口路由, lx 代码)
# 注意：CQGG 在采购路由表示「成交公告」，在招标路由表示「澄清公告」。
BUSINESS_ROUTE: dict[str, tuple[str, str]] = {
    "采购公告": ("cgxj", "CGGG"),
    "采购结果": ("cgxj", "CGJG"),
    "成交公告": ("cgxj", "CQGG"),
    "招标公告": ("zbs", "ZBGG"),
    "中标候选人公示": ("zbs", "ZBJG"),
    "中标结果公告": ("zbs", "ZBGS"),
    "澄清公告": ("zbs", "CQGG"),
    "资格预审": ("zbs", "ZGYS"),
}

BUSINESS_CLASS_MAP = {"100": "物资", "010": "工程", "001": "服务"}

# 列表路由 -> 详情路由（采购列表在 cgxj，详情在 cgs；招标/竞价同为 zbs/jps）
DETAIL_ROUTE = {"cgxj": "cgs", "zbs": "zbs", "jps": "jps"}


def parse_item(
    raw: dict,
    *,
    business_type: str,
    search_keyword: str,
    strict_filter: bool,
    source_site: str,
    route: str = "",
) -> TenderRecord | None:
    title = (raw.get("mc") or "").strip()
    if not title:
        return None

    categories = classify_title(title)
    if strict_filter and not categories:
        return None

    bm = str(raw.get("bm") or "").strip()
    lx = (raw.get("lx") or "").strip()
    lxmc = (raw.get("lxmc") or "").strip() or business_type
    business_class = str(raw.get("businessclassification") or "")

    return TenderRecord(
        business_id=bm,
        title=title,
        business_type=lxmc,
        search_keyword=search_keyword,
        source_site=source_site,
        categories=categories or ["未分类"],
        region="",
        industry=BUSINESS_CLASS_MAP.get(business_class, ""),
        platform=(raw.get("dwmc") or "").strip(),
        publish_time=(raw.get("rq") or "").strip(),
        end_time="",
        tender_project_code=bm,
        transaction_platf_code="",
        schema_version="",
        portal_url=(
            f"{BASE}/open/home/purchase-info?id={bm}&lx={lx.lower()}"
        ),
        list_type="direct",
        row_guid="",
        # 供详情接口定位路由，格式 "<route>:<lx>"，如 "zbs:zbgg"
        business_keyword=(f"{route}:{lx}".lower() if route else lx.lower()),
    )


class MinmetalsCrawler:
    def __init__(
        self,
        site: SiteConfig,
        *,
        page_size: int = 50,
        delay_seconds: float = 6.0,
        timeout: int = 30,
    ) -> None:
        self.site = site
        self.page_size = page_size
        self.delay_seconds = delay_seconds
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "zh-CN,zh;q=0.9",
                "Referer": site.portal_url,
                "X-Requested-With": "XMLHttpRequest",
            }
        )
        self.crypto = MinmetalsCrypto(self.session, timeout=timeout)
        self._warmed = False

    def _warmup(self) -> None:
        if self._warmed:
            return
        self.crypto.warmup()
        self._warmed = True

    def _api_path(self, business_type: str) -> str:
        route, _ = BUSINESS_ROUTE[business_type]
        return f"{BASE}/open/homepage/{route}/by-lx-page"

    def fetch_page(
        self,
        *,
        keyword: str,
        business_type: str,
        page_no: int,
        buyer: str = "",
    ) -> dict:
        _, lx = BUSINESS_ROUTE[business_type]
        param = {
            "inviteMethod": "",
            "businessClassfication": "",
            "mc": keyword,
            "lx": lx,
            "dwmc": buyer or "",
            "pageIndex": page_no,
        }
        self._warmup()
        last = ""
        for _ in range(3):
            resp = self.crypto.post(self._api_path(business_type), param)
            try:
                data = resp.json()
            except Exception:
                data = None
            if isinstance(data, dict) and isinstance(data.get("list"), list):
                return data
            last = f"status={resp.status_code} body={resp.text[:120]!r}"
            # 「非法请求」多为 WAF 频率限制，退避后重试
            time.sleep(max(self.delay_seconds, 8.0))
        raise RuntimeError(
            f"五矿接口返回异常（可能触发 WAF 限流，请增大间隔后重试）: {last}"
        )

    def fetch_all_for_query(
        self,
        *,
        keyword: str,
        business_type: str,
        buyer: str = "",
        max_pages: int | None = None,
        on_progress: callable | None = None,
    ) -> Iterable[dict]:
        page_no = 1
        while True:
            if max_pages is not None and page_no > max_pages:
                break
            data = self.fetch_page(
                keyword=keyword,
                business_type=business_type,
                page_no=page_no,
                buyer=buyer,
            )
            items = data.get("list") or []
            num_per_page = int(data.get("numPerPage") or self.page_size or 50)
            if on_progress:
                on_progress(
                    keyword=keyword,
                    business_type=business_type,
                    buyer=buyer,
                    page=page_no,
                    total_pages=0,
                    total_count=len(items),
                )
            if not items:
                break
            yield from items
            if len(items) < num_per_page:
                break
            page_no += 1
            time.sleep(self.delay_seconds)

    def crawl(
        self,
        keywords: list[str],
        business_types: list[str],
        *,
        strict_filter: bool = True,
        date_start: str = "",
        date_stop: str = "",
        buyer: list[str] | None = None,
        max_pages: int | None = None,
        on_progress: callable | None = None,
        log: callable = print,
    ) -> list[TenderRecord]:
        seen: set[str] = set()
        records: list[TenderRecord] = []

        keyword_list = keywords or [""]
        buyer_list = list(buyer or [""])

        for kw in keyword_list:
            for bt in business_types:
                if bt not in BUSINESS_ROUTE:
                    raise ValueError(f"五矿站点不支持业务类型: {bt}")
                list_route, _lx = BUSINESS_ROUTE[bt]
                detail_route = DETAIL_ROUTE.get(list_route, list_route)
                for b in buyer_list:
                    log(f"正在抓取: 关键词={kw!r} 单位={b!r} 类型={bt}")
                    for raw in self.fetch_all_for_query(
                        keyword=kw,
                        business_type=bt,
                        buyer=b,
                        max_pages=max_pages,
                        on_progress=on_progress,
                    ):
                        rec = parse_item(
                            raw,
                            business_type=bt,
                            search_keyword=kw,
                            strict_filter=strict_filter,
                            source_site=self.site.id,
                            route=detail_route,
                        )
                        if rec is None:
                            continue
                        if rec.dedupe_key in seen:
                            continue
                        seen.add(rec.dedupe_key)
                        records.append(rec)
                    time.sleep(self.delay_seconds)

        records.sort(
            key=lambda r: (r.publish_time or "", r.title),
            reverse=True,
        )
        return records
