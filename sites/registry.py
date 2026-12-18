"""可抓取目标站点注册表。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SiteConfig:
    id: str
    name: str
    description: str
    portal_url: str
    search_api: str
    default_keywords: tuple[str, ...]
    suggested_keywords: tuple[str, ...]
    business_types: tuple[str, ...]
    adapter: str = "cebpub"
    default_delay: float = 0.8
    enabled: bool = True


SHARED_KEYWORDS = (
    "信息安全风险评估",
    "商用密码评估",
    "商用密码应用安全性评估",
    "密码应用安全性评估",
    "数据安全风险评估",
    "网络安全等级保护测评",
    "密评",
    "渗透测试",
    "代码审计",
    "代码扫描",
    "漏洞扫描",
)


SITES: dict[str, SiteConfig] = {
    "minmetals": SiteConfig(
        id="minmetals",
        name="中国五矿集团供应链管理平台",
        description=(
            "中国五矿集团供应链管理平台（ec.minmetals.com.cn）；"
            "接口需 md5 签名 + RSA 分段加密（基于 cryptography）；"
            "业务类型：采购公告/采购结果/成交公告/招标公告/中标候选人公示/"
            "中标结果公告/澄清公告/资格预审；WAF 敏感，建议间隔 ≥6 秒；"
            "已支持招标时间解析"
        ),
        portal_url="https://ec.minmetals.com.cn/open/home/purchase-info?tabIndex=0",
        search_api="https://ec.minmetals.com.cn/open/homepage/cgxj/by-lx-page",
        default_keywords=("采购", "招标"),
        # 默认词一并加入推荐列表，保证前端展示且默认勾选
        suggested_keywords=("采购", "招标", *SHARED_KEYWORDS),
        business_types=(
            "采购公告",
            "采购结果",
            "成交公告",
            "招标公告",
            "中标候选人公示",
            "中标结果公告",
            "澄清公告",
            "资格预审",
        ),
        adapter="minmetals",
        default_delay=6.0,
    ),
}


def list_sites(*, enabled_only: bool = True) -> list[SiteConfig]:
    sites = list(SITES.values())
    if enabled_only:
        sites = [s for s in sites if s.enabled]
    return sites


def get_site(site_id: str) -> SiteConfig:
    if site_id not in SITES:
        raise KeyError(f"未知站点: {site_id}")
    site = SITES[site_id]
    if not site.enabled:
        raise KeyError(f"站点未启用: {site_id}")
    return site
