#!/usr/bin/env python3
"""
MediaExtract — serveur local (Flask) : API + interface.

L'interface est servie sur 127.0.0.1 uniquement. Toutes les routes /api/ exigent
un jeton de session (en-tête X-ME-Token ou paramètre ?t=) : un site web ouvert
dans un navigateur ne peut donc pas piloter MediaExtract à votre insu.
"""
from core import noconsole
noconsole.install()

import json
import logging
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import uuid

from flask import Flask, Response, abort, jsonify, render_template, request, send_file

from core import APP_VERSION, analyze as analyzer, clipboard, engine, events, formats, legacy, notify, paths, places, settings, subscriptions, tools
from core.downloads import AUDIO_FORMATS, get_manager, human_size, is_playlist_url, recycle
from core.media_jobs import get_manager as get_jobs
from core.store import load_json, save_json

log = logging.getLogger("app")

app = Flask(__name__, template_folder=paths.TEMPLATES_DIR, static_folder=paths.STATIC_DIR, static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024
app.register_blueprint(legacy.bp)

TOKEN = os.environ.get("MEDIAEXTRACT_TOKEN") or secrets.token_urlsafe(24)
FLASK_PORT = int(os.environ.get("MEDIAEXTRACT_PORT", 5555))
BROWSER = None          # core.browser.BrowserController (fourni par le lanceur)
LAUNCHER = None         # objet avec quit() / restart()
UI_STATE = {"focused": True, "last_seen": time.time()}

OPEN_ROUTES = {"/api/ping", "/api/inject"}
VIDEO_EXT = {"mp4", "mkv", "mov", "avi", "flv", "wmv", "webm", "3gp", "m4v", "ts", "mpg", "mpeg"}
AUDIO_EXT = {"mp3", "m4a", "wav", "aac", "flac", "ogg", "opus", "aiff", "mka", "wma", "alac"}
IMAGE_EXT = {"jpg", "jpeg", "png", "gif", "webp", "bmp", "avif", "svg"}


# ══════════════════════════════════════════════════════════════════════
#  Sécurité
# ══════════════════════════════════════════════════════════════════════
@app.before_request
def _guard():
    # Seul cet ordinateur : un site qui ferait pointer son nom vers 127.0.0.1 (DNS rebinding) lirait sinon le jeton de la page.
    if request.host.rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
        return jsonify({"error": "Adresse refusée"}), 403
    p = request.path
    if not p.startswith("/api/") or p in OPEN_ROUTES:
        return None
    tok = request.headers.get("X-ME-Token") or request.args.get("t")
    if not tok or not secrets.compare_digest(tok, TOKEN):
        return jsonify({"error": "Accès refusé (jeton invalide)"}), 403
    return None


@app.after_request
def _headers(resp):
    if request.path in ("/api/inject",):
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Methods"] = "POST,OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    if request.path == "/":
        resp.headers["Content-Security-Policy"] = "frame-ancestors 'self'"
    if request.path.startswith("/static/"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


def body():
    return request.get_json(silent=True, force=True) or {}


def ok(**kw):
    return jsonify(dict({"ok": True}, **kw))


def err(msg, code=400):
    return jsonify({"ok": False, "error": msg}), code


# ══════════════════════════════════════════════════════════════════════
#  Interface
# ══════════════════════════════════════════════════════════════════════
@app.route("/")
def index():
    s = settings.get()
    return render_template("index.html", token=TOKEN, version=APP_VERSION,
                           boot=json.dumps({"appearance": s["appearance"], "mode": s["mode"]}, ensure_ascii=False))


@app.route("/favicon.ico")
def favicon():
    return send_file(os.path.join(paths.STATIC_DIR, "img", "icon.png"), mimetype="image/png")


@app.route("/api/ping")
def ping():
    return jsonify({"app": "MediaExtract", "version": APP_VERSION, "pid": os.getpid()})


@app.route("/api/events")
def sse():
    return Response(events.stream(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.route("/api/state")
def state():
    dm = get_manager()
    return jsonify({
        "version": APP_VERSION,
        "settings": settings.get(),
        "downloads": dm.snapshot(),
        "summary": dm.summary(),
        "jobs": get_jobs().list(),
        "subscriptions": subscriptions.list_subs(),
        "tools": {"ffmpeg": bool(tools.ffmpeg_path()), "node": bool(tools.node_path() or tools.deno_path()),
                  "edge": bool(BROWSER and BROWSER.is_alive())},
        "clipboard": clipboard.last_detection(),
        "home": paths.HOME,
    })


@app.route("/api/ui/focus", methods=["POST"])
def ui_focus():
    UI_STATE["focused"] = bool(body().get("focused"))
    UI_STATE["last_seen"] = time.time()
    return ok()


# ══════════════════════════════════════════════════════════════════════
#  Réglages
# ══════════════════════════════════════════════════════════════════════
@app.route("/api/settings", methods=["GET", "POST"])
def settings_route():
    if request.method == "POST":
        patch = body()
        patch.pop("version", None)
        s = settings.update(patch)
        events.publish("settings", s)
        return ok(settings=s)
    return jsonify(settings.get())


@app.route("/api/settings/reset", methods=["POST"])
def settings_reset():
    s = settings.reset(body().get("section"))
    events.publish("settings", s)
    return ok(settings=s)


@app.route("/api/settings/export")
def settings_export():
    data = {"settings": settings.get(), "subscriptions": load_json(paths.SUBS_FILE, list),
            "tutorials": load_json(paths.TUTORIALS_FILE, list), "exported": time.strftime("%Y-%m-%d %H:%M")}
    return Response(json.dumps(data, ensure_ascii=False, indent=2), mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=MediaExtract-sauvegarde.json"})


@app.route("/api/settings/import", methods=["POST"])
def settings_import():
    f = request.files.get("file")
    try:
        data = json.load(f) if f else body()
        if "settings" in data:
            settings.update(data["settings"])
        if isinstance(data.get("tutorials"), list):
            save_json(paths.TUTORIALS_FILE, data["tutorials"])
        if isinstance(data.get("subscriptions"), list):
            save_json(paths.SUBS_FILE, data["subscriptions"])
        events.publish("settings", settings.get())
        return ok()
    except Exception as e:
        return err(f"Fichier invalide : {e}")


# ══════════════════════════════════════════════════════════════════════
#  Dossiers & fichiers (boîtes de dialogue natives, sans console)
# ══════════════════════════════════════════════════════════════════════
@app.route("/api/places")
def places_route():
    """Tout ce qu'il faut pour choisir une destination en un clic : dossiers par type, clés USB, favoris, récents."""
    s = settings.get()
    kinds = {k: {"label": places.LABELS[k], "path": places.folder_for(k, s), "free": places.space(places.folder_for(k, s))} for k in ("video", "audio", "image")}
    quick = [{"name": places.LABELS[k], "path": places.known(k)} for k in ("desktop", "downloads", "documents", "video", "audio", "image")]
    return ok(kinds=kinds, drives=places.drives(), quick=[q for q in quick if os.path.isdir(q["path"])], favorites=s.get("favorites", []),
              recent=[d for d in s.get("recent_dirs", []) if os.path.isdir(d)][:6], mode=s.get("folder_mode"))


@app.route("/api/fs/list", methods=["POST"])
def fs_list():
    d = body()
    exts = {"video": VIDEO_EXT, "media": VIDEO_EXT | AUDIO_EXT, "image": IMAGE_EXT, "cookies": {"txt"}, "any": set()}.get(d.get("kind"))
    path = d.get("path") or places.known("video")
    while path and not os.path.isdir(path):          # clé débranchée, dossier supprimé : on remonte au lieu d'échouer
        up = os.path.dirname(path)
        path = up if up != path else places.known("video")
        if up == path and not os.path.isdir(path):
            path = os.path.expanduser("~")
    try:
        return ok(**places.listing(path, exts))
    except OSError as e:
        return err(f"Dossier inaccessible : {e.strerror or e}")


@app.route("/api/fs/mkdir", methods=["POST"])
def fs_mkdir():
    d = body()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (d.get("name") or "").strip())[:80].rstrip(". ")
    if not name or not os.path.isdir(d.get("parent") or ""):
        return err("Nom ou emplacement invalide")
    new = os.path.join(d["parent"], name)
    try:
        os.makedirs(new, exist_ok=True)
    except OSError as e:
        return err(f"Création impossible : {e.strerror or e}")
    return ok(path=new)


@app.route("/api/folder")
def get_folder():
    return jsonify({"folder": settings.main_folder()})


@app.route("/api/set-folder", methods=["POST"])
def set_folder():
    """Dossier par défaut d'un type (kind = video | audio | image) ; chemin vide = dossier du système."""
    d = body()
    folder, kind = (d.get("folder") or "").strip(), d.get("kind")
    try:
        if folder:
            places.prepare(folder)
        if kind in ("video", "audio", "image"):
            settings.update({"folder_mode": "type", "folders": {kind: folder}})
        elif folder:
            settings.update({"folder_mode": "single", "download_folder": folder})
        else:
            settings.update({"folder_mode": "type"})
        events.publish("settings", settings.get())
        return ok(folder=folder)
    except places.PlaceError as e:
        return err(str(e))


@app.route("/api/folders/recent")
def folders_recent():
    s = settings.get()
    return jsonify({"recent": s.get("recent_dirs", []), "current": settings.main_folder(), "favorites": s.get("favorites", [])})


@app.route("/api/folders/favorites", methods=["GET", "POST"])
def folders_favorites():
    s = settings.get()
    if request.method == "POST":
        d = body()
        folder = (d.get("folder") or settings.main_folder()).strip()
        name = (d.get("name") or os.path.basename(folder) or folder).strip()
        favs = [f for f in s.get("favorites", []) if f.get("path") != folder]
        favs.insert(0, {"name": name, "path": folder})
        settings.update({"favorites": favs})
    return jsonify({"ok": True, "favorites": settings.get().get("favorites", []), "current": settings.main_folder()})


@app.route("/api/folders/favorites/delete", methods=["POST"])
def folders_favorites_delete():
    folder = body().get("folder", "")
    favs = [f for f in settings.get().get("favorites", []) if f.get("path") != folder]
    settings.update({"favorites": favs})
    return ok(favorites=favs)


def _open_path(path, select=False):
    """(réussite, message)"""
    if not path:
        return False, "Aucun fichier à ouvrir."
    if not os.path.exists(path):
        parent = os.path.dirname(path)
        if os.path.isdir(parent) and select:
            places.open_path(parent)
            return True, "Le fichier n'est plus là (déplacé, renommé ou supprimé) : voici son dossier."
        return False, ("Le fichier n'est plus à cet endroit : " + path) if os.path.isdir(parent) else ("Emplacement introuvable (clé ou disque débranché ?) : " + parent)
    try:
        places.reveal(path) if select and os.path.isfile(path) else places.open_path(path)
        return True, ""
    except OSError as e:
        return False, f"Windows n'a pas de programme pour ouvrir ce fichier ({e.strerror or e})."


def _opened(res):
    return jsonify({"ok": res[0], "message": res[1]})


@app.route("/api/open-folder", methods=["GET", "POST"])
def open_folder():
    d = body() if request.method == "POST" else request.args
    path = d.get("path") or places.folder_for(d.get("kind") or "video", settings.get())
    return _opened(_open_path(path))


@app.route("/api/open-file", methods=["POST"])
def open_file():
    return _opened(_open_path(body().get("path")))


@app.route("/api/reveal", methods=["POST"])
def reveal():
    return _opened(_open_path(body().get("path"), select=True))


# ══════════════════════════════════════════════════════════════════════
#  Analyse, recherche, téléchargements
# ══════════════════════════════════════════════════════════════════════
@app.route("/api/analyze", methods=["POST"])
def analyze_route():
    d = body()
    url = (d.get("url") or "").strip()
    if not url:
        return err("URL requise")
    want = d.get("playlist")
    if d.get("extract_playlist"):
        want = True
    return jsonify(analyzer.analyze(url, want_playlist=want))


@app.route("/api/plan", methods=["POST"])
def plan_route():
    """Ce que donnera le choix en cours : pistes, conversions, poids, place restante."""
    d = body()
    out = analyzer.output(d.get("aid"), d.get("choice") or {}, d.get("section"))
    if out is None:
        return err("Analyse expirée : relancez l'analyse du lien.", 410)
    p = out["plan"]
    folder = d.get("folder") or places.folder_for("audio" if p.get("content") == "audio" else "video", settings.get())
    free = places.space(folder)
    out["folder"], out["free"] = folder, free
    if p["ok"]:
        if free is None:
            p["warnings"].append("Destination absente : branchez la clé ou le disque.")
        elif p["size"] > free:
            p["warnings"].append("Pas assez de place à cet endroit.")
        elif p["size"] > 4294967295 and places.fs_type(folder) == "FAT32":
            p["warnings"].append("Cette clé (FAT32) refuse les fichiers de plus de 4 Go.")
    return ok(**out)


@app.route("/api/search", methods=["POST"])
def search_route():
    d = body()
    q = (d.get("q") or "").strip()
    if not q:
        return err("Recherche vide")
    try:
        return ok(results=analyzer.search(q, d.get("site", "youtube"), int(d.get("limit") or 24)))
    except Exception as e:
        return err(str(e)[:300], 500)


def _dl_opts(d):
    """Convertit une requête (nouvelle ou format v1) en options de téléchargement."""
    o = {}
    for k in ("preset", "kind", "container", "quality", "section", "subtitles", "sponsorblock", "split_chapters",
              "title", "thumbnail", "uploader", "group", "start_at", "duration", "indices",
              "content", "vcodec", "acodec", "abr", "lang"):
        if d.get(k) not in (None, ""):
            o[k] = d[k]
    if d.get("dest_folder") or d.get("folder"):
        o["folder"] = d.get("dest_folder") or d.get("folder")
    if d.get("custom_title") or d.get("custom_name"):
        o["custom_name"] = d.get("custom_title") or d.get("custom_name")
    # Compatibilité v1
    mf = (d.get("merge_format") or "").lower()
    if mf and "container" not in o:
        o["container"] = mf
    if d.get("type") == "image":
        o["kind"] = "image"
    fid = d.get("format_id") or ""
    m = re.search(r"height<=(\d+)", fid)
    if m and "quality" not in o:
        o["quality"] = m.group(1)
    if o.get("container") in AUDIO_FORMATS:
        o["kind"] = "audio"
    return o


@app.route("/api/download", methods=["POST"])
def download_route():
    d = body()
    url = (d.get("url") or "").strip()
    if not url:
        return err("URL manquante")
    if url.startswith("blob:"):
        return err("Les liens « blob: » ne sont pas téléchargeables directement : ouvrez la page dans le Navigateur intégré.")
    o = _dl_opts(d)
    dm = get_manager()
    if d.get("playlist") or (d.get("expand_playlist") and is_playlist_url(url)):
        it = dm.add_playlist(url, o, d.get("source", "app"))
    else:
        it = dm.add(url, o, d.get("source", "app"))
    return jsonify({"ok": True, "download_id": it["id"], "item": it})


URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.I)


def extract_urls(text):
    out = []
    for u in URL_RE.findall(text or ""):
        u = u.rstrip(").,;]")
        if not u.lower().startswith("http"):
            u = "https://" + u
        if u not in out:
            out.append(u)
    return out


@app.route("/api/downloads/batch", methods=["POST"])
def download_batch():
    d = body()
    urls = d.get("urls") or extract_urls(d.get("text", ""))
    urls = [u for u in dict.fromkeys(u.strip() for u in urls) if u]
    if not urls:
        return err("Aucun lien valide trouvé")
    o = _dl_opts(d.get("options") or d)
    o["expand_playlists"] = d.get("expand_playlists", True)
    items = get_manager().add_many(urls, o, d.get("source", "app"))
    return ok(count=len(items), items=items)


@app.route("/api/downloads/groups", methods=["POST"])
def download_groups():
    """Plusieurs groupes de liens, chacun avec son dossier et son format. L'ordre des liens est respecté."""
    d = body()
    plan_ = []
    for g in d.get("groups") or []:
        urls = [u for u in dict.fromkeys(u.strip() for u in g.get("urls") or []) if u]
        if not urls:
            continue
        o = _dl_opts(dict(d.get("options") or {}, **(g.get("options") or {})))
        if g.get("folder"):
            try:
                places.prepare(g["folder"])           # une clé absente se voit tout de suite, pas après 50 échecs
            except places.PlaceError as e:
                return err(f"{g.get('name') or 'Groupe'} : {e}")
            o["folder"] = g["folder"]
        o["expand_playlists"] = d.get("expand_playlists", True)
        plan_.append((urls, o))
    if not plan_:
        return err("Aucun lien valide trouvé")
    n = sum(len(get_manager().add_many(urls, o, "app")) for urls, o in plan_)
    return ok(count=n)


@app.route("/api/extract-urls", methods=["POST"])
def extract_urls_route():
    return ok(urls=extract_urls(body().get("text", "")))


@app.route("/api/downloads")
def list_downloads():
    return jsonify(get_manager().snapshot())


@app.route("/api/download/<dl_id>")
def get_download(dl_id):
    return jsonify(get_manager().get(dl_id) or {"error": "introuvable"})


@app.route("/api/download/<dl_id>/<action>", methods=["POST"])
def download_action(dl_id, action):
    dm = get_manager()
    fn = {"pause": dm.pause, "resume": dm.resume, "retry": dm.retry, "cancel": dm.cancel, "top": dm.move_top}.get(action)
    if action == "remove":
        dm.remove(dl_id, delete_file=bool(body().get("delete_file")))
        return ok()
    if not fn:
        return err("Action inconnue")
    fn(dl_id)
    return ok()


@app.route("/api/downloads/clear", methods=["POST"])
def clear_downloads():
    n = get_manager().clear(body().get("which", "finished"))
    return jsonify({"ok": True, "cleared": n})


@app.route("/api/downloads/pause-all", methods=["POST"])
def pause_all():
    get_manager().pause_all()
    return ok()


@app.route("/api/downloads/resume-all", methods=["POST"])
def resume_all():
    get_manager().resume_all()
    return ok()


@app.route("/api/stats")
def stats():
    items = get_manager().snapshot()
    done = [i for i in items if i["status"] == "done"]
    by_platform, by_day = {}, {}
    total = 0
    for i in done:
        by_platform[i.get("platform") or "Web"] = by_platform.get(i.get("platform") or "Web", 0) + 1
        total += i.get("total") or 0
        day = time.strftime("%Y-%m-%d", time.localtime(i.get("finished") or i.get("created") or 0))
        by_day[day] = by_day.get(day, 0) + 1
    days = [time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400 * k)) for k in range(13, -1, -1)]
    return jsonify({"count": len(done), "bytes": total, "size": human_size(total),
                    "platforms": sorted(by_platform.items(), key=lambda kv: -kv[1])[:8],
                    "days": [[d, by_day.get(d, 0)] for d in days],
                    "audio": sum(1 for i in done if i.get("kind") == "audio"),
                    "video": sum(1 for i in done if i.get("kind") == "video")})


# ══════════════════════════════════════════════════════════════════════
#  Bibliothèque (fichiers téléchargés) + lecteur intégré
# ══════════════════════════════════════════════════════════════════════
def _kind(ext):
    return "video" if ext in VIDEO_EXT else "audio" if ext in AUDIO_EXT else "image" if ext in IMAGE_EXT else "other"


def _entry(p, folder):
    try:
        st = os.stat(p)
    except OSError:
        return None
    f = os.path.basename(p)
    ext = f.rsplit(".", 1)[-1].lower() if "." in f else ""
    return {"name": f, "path": p, "folder": os.path.dirname(p), "rel": os.path.relpath(p, folder), "size": st.st_size,
            "size_str": human_size(st.st_size), "ext": ext, "mtime": st.st_mtime, "kind": _kind(ext),
            "is_video": ext in VIDEO_EXT, "is_audio": ext in AUDIO_EXT, "is_image": ext in IMAGE_EXT}


def _scan(folder, recursive=True, limit=4000):
    out = []
    if not os.path.isdir(folder):
        return out
    base_depth = folder.rstrip("\\/").count(os.sep)
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        if not recursive or root.count(os.sep) - base_depth >= 3:
            dirs[:] = []
        for f in files:
            if f.endswith((".part", ".ytdl", ".tmp")) or ".part-Frag" in f:
                continue
            e = _entry(os.path.join(root, f), folder)
            if e:
                out.append(e)
            if len(out) >= limit:
                return out
    return out


@app.route("/api/files")
def list_files():
    """Sans dossier : ce que MediaExtract a produit, où que ce soit. Avec dossier : son contenu."""
    folder = request.args.get("folder")
    if folder:
        files = _scan(folder, recursive=request.args.get("recursive", "1") == "1")
    else:
        seen, files = set(), []
        mine = [f for i in get_manager().snapshot() if i["status"] == "done" for f in i.get("filepaths") or []]
        mine += [j["output"] for j in get_jobs().list() if j.get("status") == "done" and j.get("output")]
        for f in mine:
            k = os.path.normcase(f)
            if k not in seen:
                seen.add(k)
                e = _entry(f, os.path.dirname(f))
                if e:
                    files.append(e)
        # Ancien dossier unique (versions précédentes) et dossiers dédiés : tout leur contenu
        s = settings.get()
        own = {os.path.join(os.path.expanduser("~"), "MediaExtractDownloads"), s.get("download_folder")} if not os.environ.get("MEDIAEXTRACT_HOME") else {s.get("download_folder")}
        for d in filter(None, own):
            files += [e for e in _scan(d) if os.path.normcase(e["path"]) not in seen and not seen.add(os.path.normcase(e["path"]))]
    files.sort(key=lambda f: f["mtime"], reverse=True)
    return jsonify({"files": files, "folder": folder or "", "total_size": human_size(sum(f["size"] for f in files))})


@app.route("/api/library/thumb")
def library_thumb():
    path = request.args.get("path", "")
    if not os.path.isfile(path):
        abort(404)
    ext = path.rsplit(".", 1)[-1].lower()
    if ext in IMAGE_EXT:
        return send_file(path, conditional=True)
    import hashlib
    st = os.stat(path)
    key = hashlib.sha1(f"{path}|{st.st_mtime}|{st.st_size}".encode("utf-8", "replace")).hexdigest()[:20]
    out = os.path.join(paths.THUMB_DIR, key + ".jpg")
    if not os.path.isfile(out):
        ff = tools.ffmpeg_path()
        if not ff:
            abort(404)
        base = [ff, "-hide_banner", "-loglevel", "error", "-y"]
        if ext in AUDIO_EXT:
            cmd = base + ["-i", path, "-an", "-map", "0:v:0?", "-frames:v", "1", "-vf", "scale=360:-2", out]
        else:
            cmd = base + ["-ss", "4", "-i", path, "-map", "0:v:0?", "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "4", out]
        try:
            subprocess.run(cmd, capture_output=True, timeout=25)
            if not os.path.isfile(out) and ext not in AUDIO_EXT:
                subprocess.run(base + ["-i", path, "-map", "0:v:0?", "-frames:v", "1", "-vf", "scale=360:-2", out],
                               capture_output=True, timeout=25)
        except Exception:
            pass
    if not os.path.isfile(out):
        abort(404)
    resp = send_file(out, mimetype="image/jpeg")
    resp.headers["Cache-Control"] = "max-age=86400"
    return resp


@app.route("/api/media")
def media():
    path = request.args.get("path", "")
    if not os.path.isfile(path):
        abort(404)
    return send_file(path, conditional=True)


@app.route("/api/library/info")
def library_info():
    path = request.args.get("path", "")
    if not os.path.isfile(path):
        return err("Fichier introuvable", 404)
    info = tools.probe(path)
    info["size_str"] = human_size(os.path.getsize(path))
    return ok(info=info)


@app.route("/api/library/delete", methods=["POST"])
def library_delete():
    paths_ = body().get("paths") or []
    n = sum(1 for p in paths_ if recycle(p))
    return ok(deleted=n)


@app.route("/api/library/rename", methods=["POST"])
def library_rename():
    d = body()
    src = d.get("path", "")
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (d.get("name") or "").strip())
    if not os.path.isfile(src) or not name:
        return err("Nom ou fichier invalide")
    ext = os.path.splitext(src)[1]
    if not name.lower().endswith(ext.lower()):
        name += ext
    dst = os.path.join(os.path.dirname(src), name)
    if os.path.exists(dst):
        return err("Un fichier porte déjà ce nom")
    os.rename(src, dst)
    return ok(path=dst)


@app.route("/api/probe")
def probe_route():
    path = request.args.get("path", "")
    if not os.path.isfile(path):
        return err("Fichier introuvable", 404)
    info = tools.probe(path)
    info["size"] = os.path.getsize(path)
    return ok(info=info)


# ══════════════════════════════════════════════════════════════════════
#  Conversion / compression
# ══════════════════════════════════════════════════════════════════════
@app.route("/api/convert", methods=["POST"])
def convert_route():
    d = body()
    files = d.get("paths") or ([d["filepath"]] if d.get("filepath") else [])
    files = [f for f in files if os.path.isfile(f)]
    if not files:
        return err("Fichier introuvable")
    try:
        jobs = [get_jobs().convert(f, d.get("format", "mp4"), d.get("options") or {}) for f in files]
    except Exception as e:
        return err(str(e), 500)
    return jsonify({"ok": True, "jobs": jobs, "conv_id": jobs[0]["id"]})


@app.route("/api/compress", methods=["POST"])
def compress_route():
    d = body()
    files = d.get("paths") or ([d["filepath"]] if d.get("filepath") else [])
    files = [f for f in files if os.path.isfile(f)]
    if not files:
        return err("Fichier introuvable")
    opts = d.get("options") or {k: d[k] for k in ("quality", "resolution", "target_mb", "codec", "fps", "audio_kbps", "remove_audio") if k in d}
    if opts.get("resolution") in ("", None):
        opts.pop("resolution", None)
    try:
        jobs = [get_jobs().compress(f, opts) for f in files]
    except Exception as e:
        return err(str(e), 500)
    return jsonify({"ok": True, "jobs": jobs, "comp_id": jobs[0]["id"]})


@app.route("/api/jobs")
def jobs_list():
    return jsonify(get_jobs().list(request.args.get("kind")))


@app.route("/api/convert/<job_id>")
@app.route("/api/compress/<job_id>")
def job_get(job_id):
    for j in get_jobs().list():
        if j["id"] == job_id:
            return jsonify(j)
    return jsonify({"error": "introuvable"})


@app.route("/api/jobs/<job_id>/cancel", methods=["POST"])
def job_cancel(job_id):
    get_jobs().cancel(job_id)
    return ok()


@app.route("/api/jobs/<job_id>/delete", methods=["POST"])
def job_delete(job_id):
    return jsonify({"ok": get_jobs().delete(job_id, bool(body().get("delete_output")))})


@app.route("/api/jobs/clear", methods=["POST"])
def jobs_clear():
    d = body()
    return ok(cleared=get_jobs().clear(d.get("kind"), bool(d.get("delete_outputs"))))


@app.route("/api/engines/hw")
def engines_hw():
    return ok(encoders=tools.hw_encoders())


# ══════════════════════════════════════════════════════════════════════
#  Abonnements
# ══════════════════════════════════════════════════════════════════════
@app.route("/api/subs", methods=["GET", "POST"])
def subs_route():
    if request.method == "POST":
        d = body()
        if not d.get("url"):
            return err("Lien requis")
        try:
            sub = subscriptions.add(d["url"], d.get("preset"), d.get("interval_h", 6), d.get("auto", True), d.get("backlog", 0))
        except Exception as e:
            return err(f"Impossible de lire cette chaîne / playlist : {str(e)[:300]}")
        events.publish("subscriptions", subscriptions.list_subs())
        return ok(sub=sub)
    return jsonify(subscriptions.list_subs())


@app.route("/api/subs/<sub_id>", methods=["POST"])
def subs_update(sub_id):
    s = subscriptions.update(sub_id, body())
    events.publish("subscriptions", subscriptions.list_subs())
    return ok(sub=s)


@app.route("/api/subs/<sub_id>/delete", methods=["POST"])
def subs_delete(sub_id):
    subscriptions.remove(sub_id)
    events.publish("subscriptions", subscriptions.list_subs())
    return ok()


@app.route("/api/subs/<sub_id>/check", methods=["POST"])
def subs_check(sub_id):
    threading.Thread(target=subscriptions.check, args=(None if sub_id == "all" else sub_id,), daemon=True).start()
    return ok()


# ══════════════════════════════════════════════════════════════════════
#  Navigateur intégré
# ══════════════════════════════════════════════════════════════════════
@app.route("/api/browser/status")
def browser_status():
    alive = bool(BROWSER and BROWSER.is_alive())
    return jsonify({"available": alive, "tabs": BROWSER.browse_tabs() if alive else [],
                    "active": BROWSER.last_page if alive else None})


@app.route("/api/browser/open", methods=["POST"])
def browser_open():
    url = (body().get("url") or "").strip()
    if not url:
        return err("URL vide")
    if not re.match(r"^[a-z]+://", url, re.I):
        url = "https://" + url
    if BROWSER and BROWSER.is_alive():
        try:
            BROWSER.open_url(url)
            return ok(mode="integrated")
        except Exception as e:
            return err(str(e))
    import webbrowser
    webbrowser.open(url)
    return ok(mode="system")


@app.route("/api/browser/sessions")
def browser_sessions():
    return ok(sites=BROWSER.logged_sites() if BROWSER and BROWSER.is_alive() else [])


@app.route("/api/browser/clear-cookies", methods=["POST"])
def browser_clear_cookies():
    if BROWSER:
        BROWSER.clear_cookies()
    return ok()


def handle_bridge(payload, page_url):
    """Actions envoyées par la barre MediaExtract injectée dans les pages."""
    action = payload.get("action")
    dm = get_manager()
    if action == "status":
        items = [i for i in dm.snapshot() if i["status"] in ("downloading", "processing", "starting")]
        prog = round(sum(i.get("progress") or 0 for i in items) / len(items), 1) if items else 0
        return {"ok": True, "summary": dm.summary(), "progress": prog}
    if action == "download":
        url = payload.get("url") or page_url
        mode = payload.get("mode", "video")
        fmt = (payload.get("format") or "mp4").lower()
        o = {"title": payload.get("title") or "", "container": fmt, "quality": payload.get("quality") or "best",
             "kind": "audio" if (mode == "audio" or fmt in AUDIO_FORMATS) else "video"}
        if o["title"].endswith(" - YouTube"):
            o["title"] = o["title"][:-10]
        o["title"] = re.sub(r"^\(\d+\)\s*", "", o["title"])
        if BROWSER:
            try:
                o["cookies_file"] = BROWSER.export_cookies(url)
            except Exception:
                pass
        if mode == "playlist":
            it = dm.add_playlist(url, o, "browser")
            msg = "Playlist envoyée à MediaExtract : analyse en cours…"
        else:
            # Une vidéo d'une playlist : on ne garde que la vidéo
            if "watch?v=" in url:
                url = re.sub(r"[&?](list|index|pp|start_radio)=[^&]*", "", url)
            it = dm.add(url, o, "browser")
            msg = ("Audio" if o["kind"] == "audio" else "Vidéo") + " ajoutée à la file ✓"
        events.toast(msg, "success")
        return {"ok": True, "message": msg, "id": it["id"]}
    if action == "capture":
        legacy.store_capture(legacy.normalize_capture({"videos": payload.get("videos", []), "images": payload.get("images", []),
                                                       "title": payload.get("title", ""), "page_url": page_url}, "browser"))
        return {"ok": True}
    if action == "focus_app":
        if BROWSER:
            BROWSER.focus_main()
        return {"ok": True}
    return {"ok": False, "error": "action inconnue"}


# ══════════════════════════════════════════════════════════════════════
#  Apparence (fonds d'écran)
# ══════════════════════════════════════════════════════════════════════
@app.route("/api/appearance/background", methods=["POST"])
def upload_background():
    f = request.files.get("file")
    if not f:
        return err("Aucune image")
    ext = os.path.splitext(f.filename or "")[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".avif"):
        return err("Format d'image non pris en charge")
    name = f"fond_{uuid.uuid4().hex[:8]}{ext}"
    f.save(os.path.join(paths.BG_DIR, name))
    settings.update({"appearance": {"background": "custom", "background_image": name}})
    return ok(name=name, settings=settings.get())


@app.route("/api/appearance/backgrounds")
def list_backgrounds():
    files = sorted((f for f in os.listdir(paths.BG_DIR) if not f.startswith(".")),
                   key=lambda f: os.path.getmtime(os.path.join(paths.BG_DIR, f)), reverse=True)
    return ok(files=files)


@app.route("/api/appearance/bg/<name>")
def get_background(name):
    p = os.path.join(paths.BG_DIR, os.path.basename(name))
    if not os.path.isfile(p):
        abort(404)
    resp = send_file(p, conditional=True)
    resp.headers["Cache-Control"] = "max-age=604800"
    return resp


@app.route("/api/appearance/bg/<name>/delete", methods=["POST"])
def delete_background(name):
    p = os.path.join(paths.BG_DIR, os.path.basename(name))
    if os.path.isfile(p):
        os.remove(p)
    return ok()


@app.route("/api/appearance/bing", methods=["POST"])
def bing_background():
    """Image du jour Bing (fond d'écran renouvelé chaque jour)."""
    import requests
    try:
        r = requests.get("https://www.bing.com/HPImageArchive.aspx?format=js&idx=0&n=1&mkt=fr-FR", timeout=15).json()
        img = r["images"][0]
        url = "https://www.bing.com" + img["urlbase"] + "_1920x1080.jpg"
        name = f"bing_{img.get('startdate', time.strftime('%Y%m%d'))}.jpg"
        p = os.path.join(paths.BG_DIR, name)
        if not os.path.isfile(p):
            with open(p, "wb") as f:
                f.write(requests.get(url, timeout=30).content)
        settings.update({"appearance": {"background": "custom", "background_image": name}})
        return ok(name=name, title=img.get("title") or img.get("copyright", ""), settings=settings.get())
    except Exception as e:
        return err(f"Image du jour indisponible : {e}")


# ══════════════════════════════════════════════════════════════════════
#  Tutoriels personnels
# ══════════════════════════════════════════════════════════════════════
@app.route("/api/tutorials", methods=["GET", "POST"])
def tutorials_route():
    tuts = load_json(paths.TUTORIALS_FILE, list)
    if request.method == "POST":
        d = body()
        if not (d.get("title") or "").strip():
            return err("Titre requis")
        t = {k: d.get(k, "") for k in ("title", "category", "content", "video", "icon")}
        t["id"] = d.get("id") or uuid.uuid4().hex[:10]
        t["updated"] = time.time()
        tuts = [x for x in tuts if x.get("id") != t["id"]]
        tuts.insert(0, t)
        save_json(paths.TUTORIALS_FILE, tuts)
        return ok(tutorial=t, tutorials=tuts)
    return jsonify(tuts)


@app.route("/api/tutorials/<tid>/delete", methods=["POST"])
def tutorials_delete(tid):
    tuts = [x for x in load_json(paths.TUTORIALS_FILE, list) if x.get("id") != tid]
    save_json(paths.TUTORIALS_FILE, tuts)
    return ok(tutorials=tuts)


# ══════════════════════════════════════════════════════════════════════
#  Moteurs, journaux, application
# ══════════════════════════════════════════════════════════════════════
@app.route("/api/engines")
def engines():
    return jsonify(tools.status())


@app.route("/api/engines/latest")
def engines_latest():
    import requests
    try:
        v = requests.get("https://pypi.org/pypi/yt-dlp/json", timeout=10).json()["info"]["version"]
        return ok(latest=v)
    except Exception as e:
        return err(str(e))


_update_state = {"running": False}


def update_engine(quiet=False):
    """Met le moteur à jour ; le bascule tout de suite si rien ne télécharge, sinon dès que la file est vide."""
    if _update_state["running"]:
        return
    _update_state["running"] = True
    events.publish("engine_update", {"status": "running"})
    try:
        r = engine.update()
        if engine.pending and not get_manager().has_active():
            engine.reload()
        events.publish("engine_update", {"status": "done", "log": f"yt-dlp {r['version']}"})
        if r["updated"] or not quiet:
            events.toast(f"Moteur mis à jour : {r['version']}" if r["updated"] else f"Moteur déjà à jour ({r['version']})", "success")
    except Exception as e:
        log.warning("mise à jour du moteur : %s", e)
        events.publish("engine_update", {"status": "error", "log": str(e)})
        if not quiet:
            events.toast(f"Mise à jour du moteur impossible : {e}", "error")
    finally:
        _update_state["running"] = False


def _engine_loop():
    time.sleep(8)
    while True:
        try:
            if settings.get().get("engine_auto", True) and engine.due():
                update_engine(quiet=True)
            if engine.pending and not get_manager().has_active():
                engine.reload()
        except Exception:
            log.exception("moteur")
        time.sleep(60)


@app.route("/api/engines/update-ytdlp", methods=["POST"])
def update_ytdlp():
    if _update_state["running"]:
        return err("Mise à jour déjà en cours")
    threading.Thread(target=update_engine, daemon=True).start()
    return ok()


@app.route("/api/logs")
def logs():
    n = int(request.args.get("n", 300))
    try:
        with open(paths.LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()[-n:]
    except OSError:
        lines = []
    return ok(lines=[l.rstrip("\n") for l in lines], path=paths.LOG_FILE)


@app.route("/api/app/install", methods=["GET", "POST"])
def app_install():
    """Édition portable : s'installer sur cet ordinateur (raccourcis et désinstallation compris)."""
    from core import installer
    if request.method == "GET":
        return ok(available=installer.available(), folder=installer.default_dir() if installer.available() else "")
    try:
        return ok(exe=installer.install())
    except Exception as e:
        log.exception("installation")
        return err(f"Installation impossible : {e}")


@app.route("/api/app/<action>", methods=["POST"])
def app_action(action):
    if action == "open-data":
        return _opened(_open_path(paths.HOME))
    if action == "open-logs":
        return _opened(_open_path(paths.LOG_DIR))
    if action == "focus":
        if BROWSER and BROWSER.is_alive():
            BROWSER.focus_main()
            return ok()
        if LAUNCHER:
            LAUNCHER.open_window()
        return ok()
    if not LAUNCHER:
        return err("Indisponible")
    if action == "restart":
        threading.Timer(0.3, LAUNCHER.restart).start()
        return ok()
    if action == "quit":
        threading.Timer(0.3, LAUNCHER.quit).start()
        return ok()
    if action == "shortcut":
        return jsonify({"ok": LAUNCHER.create_shortcuts()})
    return err("Action inconnue")


# ══════════════════════════════════════════════════════════════════════
#  Démarrage des services
# ══════════════════════════════════════════════════════════════════════
_services_started = False


def _on_download_finished(item):
    s = settings.get()
    name = item.get("title") or "Téléchargement"
    events.publish("finished", {"id": item["id"], "title": name, "path": (item.get("filepaths") or [""])[0]})
    if s.get("notify_windows", True) and not UI_STATE.get("focused", True):
        notify.windows_toast("Téléchargement terminé", name)


def start_services():
    global _services_started
    if _services_started:
        return
    _services_started = True
    settings.get()
    dm = get_manager()
    dm.on_finished.append(_on_download_finished)
    get_jobs()
    subscriptions.start()
    threading.Thread(target=_engine_loop, daemon=True).start()
    clipboard.start(lambda urls: dm.add_many(urls, {}, "clipboard"))
    threading.Thread(target=tools.hw_encoders, daemon=True).start()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    start_services()
    print(f"MediaExtract — http://127.0.0.1:{FLASK_PORT}/  (jeton : {TOKEN})")
    app.run(host="127.0.0.1", port=FLASK_PORT, debug=False, threaded=True)
