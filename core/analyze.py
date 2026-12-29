"""Analyse d'un lien : vidéo(s), qualités disponibles avec taille estimée, playlist, images de la page."""
import collections
import re
import uuid
from urllib.parse import urljoin, urlparse, parse_qs

import requests
from bs4 import BeautifulSoup

from . import engine, formats, settings, tools
from .downloads import UA, clean_error, flat_entries, get_manager, platform_of, proxy_dict, proxy_url, section_fraction

_cache = collections.OrderedDict()     # analyses récentes : recalculer la sortie est instantané


def _base_opts(url):
    s = settings.get()
    o = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True}
    p = proxy_url(s, url)
    if p:
        o["proxy"] = p
    rt = tools.js_runtimes()
    if rt:
        o["js_runtimes"] = rt
    return o


def fmt_duration(secs):
    if not secs:
        return ""
    secs = int(secs)
    h, r = divmod(secs, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def remember(info):
    aid = uuid.uuid4().hex[:12]
    _cache[aid] = {k: info.get(k) for k in ("formats", "duration", "url", "format_id", "vcodec", "acodec", "width", "height", "fps", "tbr", "ext", "filesize",
                                            "filesize_approx", "language", "protocol")}
    while len(_cache) > 300:
        _cache.popitem(last=False)
    return aid


def output(aid, choice, section=None):
    """Prévision complète pour l'écran : fichier final, poids par qualité, langues disponibles."""
    info = _cache.get(aid)
    if info is None:
        return None
    fr = section_fraction(section, info.get("duration"))
    return {"plan": formats.plan(info, choice, fr), "tiles": formats.tiles(info, choice, fr), "languages": formats.languages(info),
            "has_audio": any(True for _ in formats.tracks(info)[1]) or any(v["muxed"] for v in formats.tracks(info)[0])}


def analyze(url, want_playlist=None):
    url = url.strip()
    if not re.match(r"^[a-z]+://", url, re.I):
        url = "https://" + url
    result = {"url": url, "platform": platform_of(url), "videos": [], "images": [], "playlist": None, "error": ""}

    q = parse_qs(urlparse(url).query)
    has_list = "list" in q and not q["list"][0].upper().startswith("RD")
    result["has_playlist"] = has_list

    # 1. Playlist / chaîne demandée explicitement
    if want_playlist or (want_playlist is None and has_list and "v" not in q):
        try:
            entries, title = flat_entries(url)
            if entries:
                result["playlist"] = {"title": title, "count": len(entries), "url": url, "entries": [
                    dict(e, duration_str=fmt_duration(e["duration"])) for e in entries]}
                return result
        except Exception as e:
            result["error"] = clean_error(e)

    # 2. Vidéo unique (avec formats détaillés)
    try:
        info = get_manager().probe(url)
        if info and info.get("_type") == "playlist":
            entries = [e for e in info.get("entries") or [] if e]
            if len(entries) > 1:
                result["playlist"] = {"title": info.get("title") or "Playlist", "count": len(entries), "url": url, "entries": [{
                    "id": e.get("id"), "url": e.get("webpage_url") or e.get("url"), "title": e.get("title"),
                    "duration": e.get("duration") or 0, "duration_str": fmt_duration(e.get("duration")),
                    "thumbnail": e.get("thumbnail") or "", "uploader": e.get("uploader") or ""} for e in entries]}
                return result
            info = entries[0] if entries else None
        if info:
            tools.read_codecs(info, proxy_url(settings.get(), url))
            result["videos"].append({
                "id": uuid.uuid4().hex[:10],
                "url": info.get("webpage_url") or url,
                "title": info.get("title") or "Sans titre",
                "thumbnail": info.get("thumbnail") or "",
                "duration": info.get("duration") or 0,
                "duration_str": fmt_duration(info.get("duration")),
                "uploader": info.get("uploader") or info.get("channel") or "",
                "view_count": info.get("view_count"),
                "like_count": info.get("like_count"),
                "upload_date": info.get("upload_date") or "",
                "description": (info.get("description") or "")[:600],
                "aid": remember(info),
                "chapters": [{"title": c.get("title"), "start": c.get("start_time")} for c in (info.get("chapters") or [])][:80],
                "subtitles": sorted(set(list((info.get("subtitles") or {}).keys())))[:40],
                "auto_subtitles": "fr" in (info.get("automatic_captions") or {}),
                "extractor": info.get("extractor_key") or "",
                "is_live": bool(info.get("is_live")),
            })
            result["page_title"] = info.get("title") or ""
            return result
    except Exception as e:
        result["error"] = clean_error(e)

    # 3. Repli : images (et vidéos HTML5) de la page
    try:
        result.update(scrape_page(url))
        if result["images"] or result["videos"]:
            result["error"] = result["error"] if not result["videos"] else ""
    except Exception as e:
        result["scrape_error"] = str(e)[:300]
    return result


def scrape_page(url):
    s = settings.get()
    r = requests.get(url, headers={"User-Agent": s.get("user_agent") or UA, "Accept-Language": "fr,en;q=0.8"},
                     timeout=25, proxies=proxy_dict(s, url))
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out = {"page_title": (soup.title.get_text(strip=True) if soup.title else ""), "images": [], "videos": []}
    seen = set()

    def res(src):
        if not src or src.startswith(("data:", "javascript:")):
            return None
        return urljoin(url, src)

    for img in soup.find_all("img"):
        src = res(img.get("src") or img.get("data-src") or img.get("data-lazy-src") or img.get("data-original"))
        srcset = img.get("srcset") or img.get("data-srcset")
        if srcset:
            try:
                src = res(srcset.split(",")[-1].strip().split(" ")[0]) or src
            except Exception:
                pass
        if src and src not in seen:
            seen.add(src)
            out["images"].append({"id": uuid.uuid4().hex[:10], "url": src, "alt": (img.get("alt") or "")[:80],
                                  "width": _int(img.get("width")), "height": _int(img.get("height"))})
    img_ext = re.compile(r"\.(jpe?g|png|gif|webp|bmp|avif)(\?.*)?$", re.I)
    for a in soup.find_all("a", href=True):
        src = res(a["href"])
        if src and img_ext.search(src) and src not in seen:
            seen.add(src)
            out["images"].append({"id": uuid.uuid4().hex[:10], "url": src, "alt": a.get_text(strip=True)[:80], "width": 0, "height": 0})
    for v in soup.find_all(["video", "source"]):
        src = res(v.get("src"))
        if src and src not in seen and not src.startswith("blob:"):
            seen.add(src)
            out["videos"].append({"id": uuid.uuid4().hex[:10], "url": src, "title": out["page_title"] or "Vidéo",
                                  "thumbnail": res(v.get("poster")) or "", "duration": 0, "duration_str": "",
                                  "uploader": "", "direct": True})
    return out


def _int(v):
    try:
        return int(str(v).replace("px", "").strip())
    except Exception:
        return 0


def search(query, site="youtube", limit=24):
    prefix = {"youtube": "ytsearch", "soundcloud": "scsearch", "youtube_music": "ytsearch"}.get(site, "ytsearch")
    o = _base_opts("")
    o.update({"extract_flat": "in_playlist", "noplaylist": False})
    with engine.mod.YoutubeDL(o) as ydl:
        info = ydl.extract_info(f"{prefix}{int(limit)}:{query}", download=False)
    results = []
    for e in (info or {}).get("entries") or []:
        if not e:
            continue
        thumbs = e.get("thumbnails") or []
        eurl = e.get("url") or e.get("webpage_url") or ""
        if site.startswith("youtube") and e.get("id"):
            eurl = f"https://www.youtube.com/watch?v={e['id']}"
        thumb = e.get("thumbnail") or (thumbs[-1].get("url") if thumbs else "")
        if not thumb and site.startswith("youtube") and e.get("id"):
            thumb = f"https://i.ytimg.com/vi/{e['id']}/hqdefault.jpg"
        results.append({"id": e.get("id"), "url": eurl, "title": e.get("title") or "", "uploader": e.get("channel") or e.get("uploader") or "",
                        "duration": e.get("duration") or 0, "duration_str": fmt_duration(e.get("duration")),
                        "view_count": e.get("view_count"), "thumbnail": thumb})
    return results


# Liens pris en charge (pour la détection du presse-papiers)
_extractors = None


def is_media_url(url):
    global _extractors
    if not re.match(r"^https?://", url or "", re.I):
        return False
    if re.search(r"\.(mp4|webm|mkv|mov|mp3|m4a|flac|wav|m3u8)(\?|$)", url, re.I):
        return True
    if _extractors is None:
        _extractors = [ie for ie in engine.mod.extractor.gen_extractor_classes() if ie.ie_key() not in ("Generic",)]
    for ie in _extractors:
        try:
            if ie.suitable(url):
                return True
        except Exception:
            continue
    return False
