"""One isolated HTTP client per search. No browser session or automatic retries."""

import asyncio
import io
import re
import time
import urllib.request
from urllib.parse import urlsplit

import httpx
import PicImageSearch as pic
from PIL import Image, ImageOps
from key_store import values as secrets

SERVICES = {
    "anime": (
        "AnimeTrace",
        "https://www.animetrace.com/",
        pic.AnimeTrace,
        "animetrace.com",
    ),
    "trace": ("trace.moe", "https://trace.moe/", None, "trace.moe"),
    "sauce": ("SauceNAO", "https://saucenao.com/", pic.SauceNAO, "saucenao.com"),
    "iqdb": ("IQDB", "https://iqdb.org/", pic.Iqdb, "iqdb.org"),
    "ascii": ("ascii2d", "https://ascii2d.net/", pic.Ascii2D, "ascii2d.net"),
    "yandex": (
        "Yandex Images",
        "https://yandex.com/images/",
        pic.Yandex,
        "yandex.com",
        "yandex.ru",
    ),
    "lens": ("Google Lens", "https://lens.google.com/", pic.GoogleLens, "google.com"),
    "bing": (
        "Bing Visual Search",
        "https://www.bing.com/visualsearch",
        pic.Bing,
        "bing.com",
    ),
    "tin": ("TinEye", "https://tineye.com/", pic.Tineye, "tineye.com"),
    "baidu": ("百度识图", "https://image.baidu.com/", pic.BaiDu, "baidu.com"),
}
MODELS = {
    "anime_model_lovelive": "动画 · lovelive",
    "pre_stable": "动画 · aqours",
    "anime": "动画 · gochiusa",
    "full_game_model_kira": "Galgame · kira",
    "game_model_kirakira": "Galgame · kirakira",
    "game": "Galgame · 经典",
}
LIMITS = {"trace": 87, "sauce": 65, "iqdb": 70}


def prepare(raw, preview=False):
    with Image.open(
        io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP", "BMP", "GIF"]
    ) as src:
        if src.width * src.height > 32_000_000:
            raise ValueError()
        src.seek(0)
        im = ImageOps.exif_transpose(src)
        side = 2400 if preview else 1400
        im.thumbnail((side, side), Image.Resampling.LANCZOS)
        rgba = im.convert("RGBA")
        img = Image.new("RGB", rgba.size, "white")
        img.paste(rgba, mask=rgba.getchannel("A"))
        out = io.BytesIO()
        if preview:
            img.save(out, "PNG")
        else:
            img.save(out, "JPEG", quality=91)
        return out.getvalue()


class Issue(Exception):
    pass


def link(value, thumb=False):
    s = str(value or "").strip()
    if thumb and re.fullmatch(
        r"data:image/(?:png|jpeg|webp);base64,[A-Za-z0-9+/=]{1,200000}", s
    ):
        return s
    if s.startswith("//"):
        s = "https:" + s
    try:
        u = urlsplit(s)
        if (
            len(s) > 4096
            or "\\" in s
            or not u.hostname
            or u.username
            or u.scheme not in ("http", "https")
            or any(v and v in s for v in secrets.values())
        ):
            return ""
        if thumb and not re.search(
            r"(^|\.)(trace\.moe|saucenao\.com|iqdb\.org|ascii2d\.net|yandex\.net|yandex\.ru|bing\.net|bing\.com|gstatic\.com|googleusercontent\.com|tineye\.com|bdstatic\.com|baidu\.com)$",
            u.hostname,
        ):
            return ""
        return ("https:" + s[5:]) if thumb and s.startswith("http:") else s
    except ValueError:
        return ""


def item(
    title="", character="", author="", url="", thumb="", image="", score=None, **extra
):
    return dict(
        title=str(title or "")[:240],
        character=str(character or "")[:100],
        author=str(author or "")[:120],
        url=link(url),
        thumb=link(thumb, True),
        image=link(image),
        score=score,
        **extra,
    )


def proxy_url(value):
    if value == "system":
        proxies = urllib.request.getproxies()
        return proxies.get("https") or proxies.get("http") or proxies.get("all")
    if value == "direct":
        return None
    u = urlsplit(value)
    if (
        u.scheme not in ("http", "https", "socks5")
        or not u.hostname
        or not u.port
        or u.username
        or u.password
    ):
        raise ValueError()
    return value


def check_error(msg):
    if re.search(
        "quota|rate limit|too many|limit exceeded|使用上限|频繁|配额|上限", msg, re.I
    ):
        raise Issue("limit", "服务配额或频率受限，请稍后再试")
    if re.search(
        "captcha|verify you are human|just a moment|访问验证|安全验证|人机验证|验证码|unusual traffic",
        msg,
        re.I,
    ):
        raise Issue("verify", "请到官网完成验证")


async def lookup(key, data, model, proxy, timeout, diagnostic=None):
    name, home, engine, *domains = SERVICES[key]
    last = ""

    async def guard(req):
        if req.url.scheme != "https" or not any(
            req.url.host == d or req.url.host.endswith("." + d) for d in domains
        ):
            raise Issue("verify", "服务要求跳转至其他站点，请手动继续")
        if (
            "captcha" in req.url.path
            or "/sorry/" in req.url.path
            or req.url.host.startswith("consent.")
        ):
            raise Issue("verify", "官网要求确认或验证")

    async def inspect(resp):
        nonlocal last
        if resp.is_redirect:
            return
        await resp.aread()
        last = resp.text
        status = resp.status_code
        if diagnostic:
            diagnostic(status, last)
        if key == "yandex" and "temporarily turned off yandex.com" in last:
            raise Issue("api", "Yandex 公告服务暂时关闭")
        if key == "lens" and "trouble accessing Google Search" in last:
            raise Issue("parse", "仅返回浏览器跳转页，请在官网继续")
        if status == 429:
            raise Issue("limit", "HTTP 429 · 请求过于频繁")
        if key == "sauce" and "anonymous account" in last:
            raise Issue("verify", "匿名 API 不可用，请配置 Key 或前往官网")
        if status in (401, 403):
            raise Issue("verify", f"HTTP {status} · 拒绝访问或需要授权")
        if status >= 400:
            check_error(last[:1500])
            raise Issue("api", f"服务返回 HTTP {status}")
        if "html" in resp.headers.get("content-type", ""):
            check_error(
                " ".join(re.findall(r"<title[^>]*>(.*?)</title>", last, re.I | re.S))
            )
            if re.search(
                "cf-chl-|g-recaptcha-response|showcaptcha|/sorry/index", last, re.I
            ):
                raise Issue("verify", "页面要求验证")

    async with httpx.AsyncClient(
        proxy=proxy_url(proxy),
        trust_env=False,
        timeout=timeout,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/132.0.0.0 Safari/537.36"
        },
        follow_redirects=True,
        max_redirects=5,
        event_hooks={"request": [guard], "response": [inspect]},
    ) as client:
        if key == "trace":
            secret = secrets.get("TRACE_MOE_KEY")
            res = await client.post(
                "https://api.trace.moe/search?anilistInfo",
                files={"image": ("query.jpg", data, "image/jpeg")},
                headers={"x-trace-key": secret} if secret else {},
            )
            obj = res.json()
            if obj.get("error"):
                check_error(obj["error"])
                raise Issue("api", "trace.moe 返回错误")
            rows = []
            for r in obj["result"][:8]:
                info = r["anilist"]
                aid = info["id"] if isinstance(info, dict) else info
                title = info.get("title", {}) if isinstance(info, dict) else {}
                rows.append(
                    item(
                        title.get("native") or title.get("romaji") or r["filename"],
                        url=f"https://anilist.co/anime/{int(aid)}",
                        thumb=r.get("image"),
                        score=round(r["similarity"] * 100, 2),
                        episode=r.get("episode"),
                        seconds=int(r["from"]),
                    )
                )
            return rows
        kwargs = {}
        args = {"file": data}
        if key == "anime":
            args["model"] = model
            kwargs["is_multi"] = 1
        if key == "sauce":
            kwargs["api_key"] = secrets.get("SAUCENAO_API_KEY") or None
        try:
            res = await engine(client=client, **kwargs).search(**args)
        except (Issue, httpx.HTTPError):
            raise
        except Exception:
            check_error(last[:1200])
            if key == "iqdb" and "No relevant matches" in last:
                return []
            raise
        if key == "anime":
            if res.code not in (0, 200, 17720):
                check_error(last[:500])
                raise Issue("api", f"AnimeTrace 业务码 {int(res.code)}")
            return [
                item(c.work, c.name, uncertain=bool(r.origin.get("not_confident")))
                for r in res.raw
                for c in r.characters[:3]
            ][:12]
        if key == "sauce" and (res.status or 0) < 0:
            check_error(last[:800])
            raise Issue("api", "服务拒绝请求，请检查 SauceNAO API Key")
        raw = res.pages_including + res.visual_search if key == "bing" else res.raw
        if key == "baidu":
            raw = res.exact_matches + raw
        rows = []
        for r in raw:
            attr = lambda k: getattr(r, k, None)
            if attr("hidden") or not link(attr("url")):
                continue
            rows.append(
                item(
                    attr("title") or attr("name"),
                    author=attr("author"),
                    url=r.url,
                    thumb=attr("thumbnail"),
                    image=attr("image_url"),
                    score=attr("similarity") if key in LIMITS else None,
                )
            )
            if len(rows) >= 10:
                break
        if (
            not rows
            and key not in ("iqdb", "sauce", "tin")
            and not re.search(
                "no (?:results|matches)|没有找到|未找到|cardName.{1,6}noresult",
                last,
                re.I,
            )
        ):
            check_error(last[:1200])
            raise Issue("parse", "页面未包含可识别的结果列表")
        return rows


async def search(key, data, model, proxy, timeout, diagnostic=None):
    start = time.monotonic()
    rows = []
    note = ""
    try:
        async with asyncio.timeout(timeout):
            rows = await lookup(key, data, model, proxy, timeout, diagnostic)
        status = "ok" if rows else "empty"
        if key == "anime" and rows and all(r.get("uncertain") for r in rows):
            status, note = "low", "服务标记为不确定"
        if key in LIMITS and rows and max(r["score"] or 0 for r in rows) < LIMITS[key]:
            status = "low"
            note = f"最高相似度低于本地提示线 {LIMITS[key]}%"
    except Issue as e:
        status, note = e.args
    except (TimeoutError, httpx.TimeoutException):
        status, note = "network", f"请求超时（{timeout} 秒）"
    except (httpx.TransportError, OSError) as e:
        status, note = "network", "连接失败，请检查网络与代理 · " + type(e).__name__
    except Exception as e:
        status, note = "parse", "响应格式无法识别 · " + type(e).__name__
    if any(v in str(rows) for v in secrets.values() if v):
        rows, status, note = [], "parse", "响应包含敏感字段，已丢弃"
    return dict(
        key=key,
        status=status,
        note=note,
        rows=rows,
        elapsed=round(time.monotonic() - start, 2),
    )
