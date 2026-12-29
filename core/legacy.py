"""
Fonctions héritées de MediaExtract v1, conservées à l'identique côté fonctionnel :
Tor / .onion, capture par bookmarklet, exploration de galeries (crawl), proxy de
navigation, proxy d'images, import d'URLs depuis CSV / Excel / ODS / Word / TXT.
"""
import io
import zipfile
import html
import json
import re
import socket
import threading
import time
import uuid
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from flask import Blueprint, Response, jsonify, redirect, request

from . import engine, events

bp = Blueprint("legacy", __name__)

UA_FF = "Mozilla/5.0 (Windows NT 10.0; rv:115.0) Gecko/20100101 Firefox/115.0"
injected_data = {}
inject_lock = threading.Lock()
crawl_jobs = {}
crawl_lock = threading.Lock()
CRAWL_WORKERS = 3


def format_duration(secs):
    if not secs:
        return "0:00"
    secs = int(secs)
    h, r = divmod(secs, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def format_size(b):
    if not b:
        return "?"
    for u in ["B", "KB", "MB", "GB"]:
        if b < 1024:
            return f"{b:.1f} {u}"
        b /= 1024
    return f"{b:.1f} TB"


def make_proxy_dict(use_tor, port):
    if not use_tor:
        return None
    p = f"socks5h://127.0.0.1:{port}"
    return {"http": p, "https": p}


def store_capture(payload):
    with inject_lock:
        injected_data["latest"] = payload
    events.publish("captured", payload)


# ── Tor ──────────────────────────────────────────────────────────────────
@bp.route("/api/tor-check")
def tor_check():
    port = int(request.args.get("port", 9150))
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=2)
        s.close()
        return jsonify({"ok": True, "port": port})
    except Exception as e:
        return jsonify({"ok": False, "port": port, "error": str(e)})


# ── Bookmarklet / capture ────────────────────────────────────────────────
@bp.route("/api/inject", methods=["POST", "OPTIONS"])
def inject():
    if request.method == "OPTIONS":
        return "", 204
    if request.content_type and "json" in request.content_type:
        raw = request.get_data(as_text=True)
    else:
        raw = request.form.get("data", "{}")
    try:
        data = json.loads(raw)
    except Exception:
        return jsonify({"error": "JSON invalide"}), 400
    payload = normalize_capture(data, "bookmarklet")
    store_capture(payload)
    if request.content_type and "json" not in request.content_type:
        return redirect("/?injected=1")
    return jsonify({"ok": True, "videos": len(payload["videos"]), "images": len(payload["images"])})


def normalize_capture(data, source):
    videos = []
    for v in data.get("videos", []):
        src = v.get("src") or v.get("url") or ""
        if not src:
            continue
        is_blob = src.startswith("blob:")
        videos.append({
            "id": uuid.uuid4().hex[:10], "title": v.get("title") or data.get("title", "Vidéo"),
            "duration": v.get("duration", 0) or 0, "duration_str": format_duration(v.get("duration", 0)),
            "thumbnail": v.get("poster", ""), "url": src, "is_blob": is_blob, "qualities": [], "audio": {},
            "uploader": "", "direct": True,
        })
    images = []
    for img in data.get("images", []):
        src = img.get("src") or img.get("url") or ""
        if not src or src.startswith("data:"):
            continue
        images.append({"id": uuid.uuid4().hex[:10], "url": src, "width": img.get("w", img.get("width", 0)),
                       "height": img.get("h", img.get("height", 0)), "alt": img.get("alt", "")})
    return {"url": data.get("page_url", data.get("page", "")), "page_title": data.get("title", ""), "videos": videos,
            "images": images, "page_links": data.get("page_links", []), "pagination": data.get("pagination"),
            "source": source, "injected_at": time.time()}


@bp.route("/api/injected")
def get_injected():
    with inject_lock:
        data = injected_data.get("latest")
    return jsonify(data or {"empty": True})


@bp.route("/api/injected/clear", methods=["POST"])
def clear_injected():
    with inject_lock:
        injected_data.pop("latest", None)
    return jsonify({"ok": True})


# ── Crawl ────────────────────────────────────────────────────────────────
def _extract_videos_from_page(url, proxy_str, proxy_dict):
    videos = []
    try:
        o = {"quiet": True, "no_warnings": True, "skip_download": True}
        if proxy_str:
            o["proxy"] = proxy_str
        with engine.mod.YoutubeDL(o) as ydl:
            info = ydl.extract_info(url, download=False)
        for entry in (info or {}).get("entries") or ([info] if info else []):
            if not entry:
                continue
            duration = entry.get("duration") or 0
            videos.append({"id": uuid.uuid4().hex[:10], "title": entry.get("title", "Vidéo"), "duration": duration,
                           "duration_str": format_duration(duration), "thumbnail": entry.get("thumbnail", ""),
                           "url": entry.get("webpage_url") or url, "is_blob": False, "qualities": [], "audio": {},
                           "uploader": entry.get("uploader", ""), "source_page": url})
        if videos:
            return videos
    except Exception:
        pass
    try:
        resp = requests.get(url, headers={"User-Agent": UA_FF}, timeout=25, proxies=proxy_dict)
        soup = BeautifulSoup(resp.text, "html.parser")
        for vid in soup.find_all("video"):
            src = vid.get("src") or next((s.get("src") for s in vid.find_all("source") if s.get("src")), "")
            if src:
                src = urljoin(url, src)
                videos.append({"id": uuid.uuid4().hex[:10], "title": soup.title.get_text(strip=True)[:80] if soup.title else "Vidéo",
                               "duration": 0, "duration_str": "", "thumbnail": vid.get("poster", ""), "url": src,
                               "is_blob": src.startswith("blob:"), "qualities": [], "audio": {}, "uploader": "", "source_page": url})
    except Exception:
        pass
    return videos


def _do_crawl(crawl_id, links, use_tor, tor_port):
    proxy_str = f"socks5h://127.0.0.1:{tor_port}" if use_tor else None
    proxy_dict = make_proxy_dict(use_tor, tor_port)
    sem = threading.Semaphore(CRAWL_WORKERS)

    def visit(link_info):
        url = link_info.get("href", "")
        with sem:
            try:
                vids = _extract_videos_from_page(url, proxy_str, proxy_dict)
                with crawl_lock:
                    crawl_jobs[crawl_id]["done"] += 1
                    crawl_jobs[crawl_id]["videos"].extend(vids)
                    crawl_jobs[crawl_id]["found_count"] += len(vids)
            except Exception as e:
                with crawl_lock:
                    crawl_jobs[crawl_id]["done"] += 1
                    crawl_jobs[crawl_id]["errors"].append({"url": url, "error": str(e)})

    threads = [threading.Thread(target=visit, args=(lnk,), daemon=True) for lnk in links]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    with crawl_lock:
        crawl_jobs[crawl_id]["status"] = "done"


@bp.route("/api/crawl", methods=["POST"])
def start_crawl():
    data = request.json or {}
    links = data.get("links", [])
    if not links:
        return jsonify({"error": "Aucun lien fourni"}), 400
    crawl_id = uuid.uuid4().hex
    with crawl_lock:
        crawl_jobs[crawl_id] = {"id": crawl_id, "status": "running", "total": len(links), "done": 0, "found_count": 0,
                                "videos": [], "errors": [], "started_at": time.time()}
    threading.Thread(target=_do_crawl, args=(crawl_id, links, data.get("use_tor", False), int(data.get("tor_port", 9150))),
                     daemon=True).start()
    return jsonify({"crawl_id": crawl_id, "total": len(links)})


@bp.route("/api/crawl/<crawl_id>")
def get_crawl(crawl_id):
    with crawl_lock:
        job = crawl_jobs.get(crawl_id)
    if not job:
        return jsonify({"error": "Crawl introuvable"}), 404
    resp = {k: v for k, v in job.items() if k != "videos"}
    if job["status"] == "done":
        resp["videos"] = job["videos"]
    return jsonify(resp)


def _gallery_links(gallery_url, proxy_dict):
    try:
        resp = requests.get(gallery_url, headers={"User-Agent": UA_FF}, timeout=25, proxies=proxy_dict)
        soup = BeautifulSoup(resp.text, "html.parser")
        links, seen = [], set()
        for a in soup.find_all("a", href=True):
            href = urljoin(gallery_url, a["href"])
            if href not in seen and href != gallery_url and not re.search(
                    r"\.(css|js|png|jpg|gif|svg|ico|pdf|zip|xml|json|rss)(\?|$)", href, re.I):
                seen.add(href)
                links.append({"href": href, "has_img": bool(a.find("img"))})
        links.sort(key=lambda x: 0 if x["has_img"] else 1)
        return links
    except Exception:
        return []


def _do_gallery_crawl(crawl_id, page_urls, use_tor, tor_port):
    proxy_str = f"socks5h://127.0.0.1:{tor_port}" if use_tor else None
    proxy_dict = make_proxy_dict(use_tor, tor_port)
    sem = threading.Semaphore(CRAWL_WORKERS)
    all_links = []
    lk = threading.Lock()

    def visit_gallery(url):
        with sem:
            for lnk in _gallery_links(url, proxy_dict):
                with lk:
                    if not any(x["href"] == lnk["href"] for x in all_links):
                        all_links.append(lnk)
            with crawl_lock:
                crawl_jobs[crawl_id]["done_galleries"] += 1
                crawl_jobs[crawl_id]["total_links"] = len(all_links)

    ts = [threading.Thread(target=visit_gallery, args=(u,), daemon=True) for u in page_urls]
    [t.start() for t in ts]
    [t.join() for t in ts]
    with crawl_lock:
        crawl_jobs[crawl_id]["phase"] = "vidéos"

    def visit_video(lnk):
        with sem:
            vids = _extract_videos_from_page(lnk["href"], proxy_str, proxy_dict)
            with crawl_lock:
                crawl_jobs[crawl_id]["done_links"] += 1
                crawl_jobs[crawl_id]["videos"].extend(vids)
                crawl_jobs[crawl_id]["found_count"] += len(vids)

    ts = [threading.Thread(target=visit_video, args=(l,), daemon=True) for l in all_links]
    [t.start() for t in ts]
    [t.join() for t in ts]
    with crawl_lock:
        crawl_jobs[crawl_id]["status"] = "done"


@bp.route("/api/crawl-gallery", methods=["POST"])
def start_gallery_crawl():
    data = request.json or {}
    page_urls = data.get("page_urls", [])
    if not page_urls:
        return jsonify({"error": "Aucune URL de page fournie"}), 400
    crawl_id = uuid.uuid4().hex
    with crawl_lock:
        crawl_jobs[crawl_id] = {"id": crawl_id, "status": "running", "phase": "galeries", "total_galleries": len(page_urls),
                                "done_galleries": 0, "total_links": 0, "done_links": 0, "found_count": 0, "videos": [],
                                "errors": [], "started_at": time.time()}
    threading.Thread(target=_do_gallery_crawl, args=(crawl_id, page_urls, data.get("use_tor", False),
                                                     int(data.get("tor_port", 9150))), daemon=True).start()
    return jsonify({"crawl_id": crawl_id, "total": len(page_urls)})


# ── Proxy d'images (.onion) ──────────────────────────────────────────────
@bp.route("/api/proxy-image")
def proxy_image():
    url = request.args.get("url", "").strip()
    if not url.startswith(("http://", "https://")):
        return jsonify({"error": "Paramètre url manquant"}), 400
    tor_port = int(request.args.get("tor_port", 9150))
    use_tor = request.args.get("tor", "0") == "1" or ".onion" in url
    try:
        r = requests.get(url, timeout=20, proxies=make_proxy_dict(use_tor, tor_port), headers={"User-Agent": UA_FF})
        ct = r.headers.get("Content-Type", "image/jpeg").split(";")[0].strip()
        if not ct.startswith("image/"):
            ct = "image/jpeg"
        return Response(r.content, content_type=ct, headers={"Cache-Control": "public, max-age=300"})
    except Exception:
        return Response(status=502)


# ── Import d'URLs (CSV / Excel / ODS / Word / TXT) ───────────────────────
URL_PAT = re.compile(r'https?://[^\s,;"\'<>\r\n]+', re.IGNORECASE)


@bp.route("/api/import-urls", methods=["POST"])
def import_urls():
    import csv
    f = request.files.get("file")
    if not f:
        return jsonify({"error": "Aucun fichier fourni"}), 400
    filename = (f.filename or "").lower()
    found = []
    if filename.endswith((".csv", ".txt", ".tsv")):
        raw = f.read()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        if filename.endswith(".txt"):
            for n, line in enumerate(text.splitlines(), 1):
                for u in URL_PAT.findall(line):
                    found.append({"row": n, "col": "Texte", "url": u})
        else:
            try:
                dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
            except csv.Error:
                dialect = csv.excel
            rows = list(csv.reader(io.StringIO(text), dialect))
            headers = rows[0] if rows and not any(URL_PAT.match(c or "") for c in rows[0]) else []
            for rn, row in enumerate(rows[1:] if headers else rows, 1):
                for ci, cell in enumerate(row):
                    for u in URL_PAT.findall(cell or ""):
                        found.append({"row": rn, "col": headers[ci] if ci < len(headers) else f"Colonne {ci + 1}", "url": u})
    elif filename.endswith((".xlsx", ".xlsm", ".ods", ".xls")):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(f.read()), read_only=True, data_only=True)
            for ws in wb.worksheets:
                headers = []
                for rn, row in enumerate(ws.iter_rows(values_only=True), 1):
                    if rn == 1:
                        headers = [str(c).strip() if c is not None else f"Colonne {i}" for i, c in enumerate(row, 1)]
                        if not any(URL_PAT.match(str(c or "")) for c in row):
                            continue
                    for ci, cell in enumerate(row):
                        if cell is None:
                            continue
                        for u in URL_PAT.findall(str(cell)):
                            found.append({"row": rn, "col": headers[ci] if ci < len(headers) else f"Colonne {ci + 1}", "url": u})
            wb.close()
        except Exception as exc:
            return jsonify({"error": f"Erreur de lecture Excel : {exc}"}), 400
    elif filename.endswith(".docx"):
        return import_word()
    else:
        return jsonify({"error": "Format non supporté. Utilisez .csv, .txt, .xlsx, .ods ou .docx"}), 400
    seen, out = set(), []
    for it in found:
        if it["url"] not in seen:
            seen.add(it["url"])
            out.append(it)
    return jsonify({"urls": out, "total": len(out)})


@bp.route("/api/import-word", methods=["POST"])
def import_word():
    f = request.files.get("file")
    if not f:
        return jsonify({"error": "Aucun fichier reçu"}), 400
    try:
        # Un .docx est une archive : le texte et les adresses des liens s'y lisent sans bibliothèque compilée
        f.seek(0)
        with zipfile.ZipFile(io.BytesIO(f.read())) as z:
            body = z.read("word/document.xml").decode("utf-8", "replace")
            rels = z.read("word/_rels/document.xml.rels").decode("utf-8", "replace") if "word/_rels/document.xml.rels" in z.namelist() else ""
        text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</w:p>|<w:br/>|<w:tab/>", "\n", body)))
        # Liens hypertexte (texte affiché ≠ adresse)
        text += "\n" + "\n".join(html.unescape(u) for u in re.findall(r'Target="(https?://[^"]+)"', rels))
        urls = list(dict.fromkeys(re.findall(r'https?://[^\s\'"<>]+', text)))
        return jsonify({"ok": True, "urls": [{"row": i + 1, "col": "Word", "url": u} for i, u in enumerate(urls)],
                        "total": len(urls), "count": len(urls)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ── Proxy de navigation (repli quand le navigateur intégré est indisponible) ─
@bp.route("/api/browse")
def browse_proxy():
    url = request.args.get("url", "").strip()
    tor_port = int(request.args.get("tor_port", 9150))
    use_tor = request.args.get("tor", "0") == "1" or ".onion" in url
    if not url.startswith(("http://", "https://")):
        return "<html><body>URL manquante</body></html>", 400
    try:
        r = requests.get(url, headers={"User-Agent": UA_FF}, timeout=20, allow_redirects=True,
                         proxies=make_proxy_dict(use_tor, tor_port))
        ct = r.headers.get("Content-Type", "text/html")
        if "text/html" not in ct:
            return Response(r.content, content_type=ct)
        soup = BeautifulSoup(r.content, "html.parser")
        for tag in soup.find_all(True):
            for attr in ("src", "href", "action", "data-src"):
                val = tag.get(attr, "")
                if not val or val.startswith(("data:", "javascript:", "#", "blob:", "mailto:")):
                    continue
                val = urljoin(url, val)
                if attr == "href" and tag.name == "a":
                    tag[attr] = f"/api/browse?url={requests.utils.quote(val, safe='')}&tor_port={tor_port}&tor={'1' if use_tor else '0'}"
                else:
                    tag[attr] = val
        for m in soup.find_all("meta", attrs={"http-equiv": re.compile("Content-Security-Policy", re.I)}):
            m.decompose()
        return Response(str(soup), content_type="text/html; charset=utf-8")
    except Exception as e:
        return (f"<!DOCTYPE html><html><body style='font-family:system-ui;background:#111;color:#fff;padding:40px'>"
                f"<h2>Impossible de charger cette page</h2><p>{str(e)[:300]}</p></body></html>"), 502
