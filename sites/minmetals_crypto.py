"""中国五矿集团供应链管理平台接口签名与加密。

平台列表/公示接口不要求登录，但每个请求都需要携带签名与加密参数
（逆向自前端 JS，已实测验证）：

1. ``POST /open/homepage/public`` 获取 RSA 公钥；
2. ``sign = md5(JSON.stringify(param))``（js-md5，小写 hex）；
3. 明文 = ``JSON.stringify({...param, sign, timeStamp})``；
4. RSA PKCS#1 v1.5 公钥加密：明文超过 117 字符时按 50 字符分段，
   每段加密得到 hex 后拼接，再经 ``w()`` 转成 base64；
5. ``POST`` 目标接口，body 为 ``{"param": <base64 密文>}``。

RSA 使用 ``cryptography``（见 requirements.txt），无需系统 openssl，
便于服务器部署。
"""

from __future__ import annotations

import base64
import hashlib
import json
import time

import requests
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

BASE = "https://ec.minmetals.com.cn"
PUBLIC_API = BASE + "/open/homepage/public"
PORTAL_URL = BASE + "/open/home/purchase-info?tabIndex=0"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

# RSA-1024 + PKCS#1 v1.5：单段最大 117 字节；超过则按 50 字符分段
MAX_SEG_CHARS = 117
SEGMENT_CHARS = 50
B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"


def json_dumps(obj) -> str:
    """与 JS JSON.stringify 对齐：无空格、UTF-8。"""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def w_hex_to_b64(hexstr: str) -> str:
    """复现官网 w()：把 hex 字符串按 12bit 分组转 base64。"""
    out = []
    i = 0
    n = len(hexstr)
    while i + 3 <= n:
        t = int(hexstr[i:i + 3], 16)
        out.append(B64[t >> 6] + B64[t & 63])
        i += 3
    rem = n - i
    if rem == 1:
        out.append(B64[int(hexstr[i:i + 1], 16) << 2])
    elif rem == 2:
        t = int(hexstr[i:i + 2], 16)
        out.append(B64[t >> 2] + B64[(t & 3) << 4])
    s = "".join(out)
    while len(s) % 4:
        s += "="
    return s


class MinmetalsCrypto:
    """五矿接口签名/加密器：同一 Session 内复用公钥。"""

    def __init__(self, session: requests.Session, *, timeout: int = 30) -> None:
        self.session = session
        self.timeout = timeout
        self._public_key = ""
        self._public_key_obj = None
        self._warmed = False

    def warmup(self) -> None:
        """先访问门户页获取 WAF/会话 cookie，否则公钥接口可能返回空（幂等）。"""
        if self._warmed:
            return
        try:
            self.session.get(PORTAL_URL, timeout=self.timeout)
        except requests.RequestException:
            pass
        self._warmed = True

    def ensure_public_key(self, *, force: bool = False) -> str:
        if self._public_key and not force:
            return self._public_key
        last = ""
        for _ in range(3):
            resp = self.session.post(PUBLIC_API, json={}, timeout=self.timeout)
            last = f"status={resp.status_code} body={resp.text[:80]!r}"
            try:
                pub = resp.json()
            except Exception:
                pub = resp.text.strip().strip('"')
            if isinstance(pub, dict):
                pub = (
                    pub.get("data")
                    or pub.get("result")
                    or next(iter(pub.values()), "")
                )
            pub = str(pub or "").strip().strip('"')
            if pub.startswith(("MII", "MIG")):
                self._public_key = pub
                try:
                    self._public_key_obj = serialization.load_der_public_key(
                        base64.b64decode(pub), backend=default_backend()
                    )
                except Exception as exc:  # noqa: BLE001
                    raise RuntimeError(f"五矿 RSA 公钥解析失败: {exc}") from exc
                return pub
            time.sleep(3)
        raise RuntimeError("获取五矿 RSA 公钥失败: " + last)

    def _encrypt_segment(self, seg: str) -> str:
        if self._public_key_obj is None:
            raise RuntimeError("五矿公钥未就绪")
        return self._public_key_obj.encrypt(
            seg.encode("utf-8"), padding.PKCS1v15()
        ).hex()

    def encrypt_long(self, text: str) -> str:
        if len(text) <= MAX_SEG_CHARS:
            segments = [text]
        else:
            segments = [
                text[i:i + SEGMENT_CHARS]
                for i in range(0, len(text), SEGMENT_CHARS)
            ]
        return "".join(self._encrypt_segment(s) for s in segments)

    def build_plain(self, param: dict) -> str:
        sign = hashlib.md5(json_dumps(param).encode("utf-8")).hexdigest()
        body = dict(param)
        body["sign"] = sign
        body["timeStamp"] = int(time.time() * 1000)
        return json_dumps(body)

    def sign_param(self, param: dict) -> str:
        self.ensure_public_key()
        return w_hex_to_b64(self.encrypt_long(self.build_plain(param)))

    def post(self, path: str, param: dict) -> requests.Response:
        return self.session.post(
            path, json={"param": self.sign_param(param)}, timeout=self.timeout
        )
