"""
Test de bout en bout du backend MediaExtract, dans un dossier isolé.
Lancement :  .venv\\Scripts\\python.exe tests\\test_backend.py [--network]
Sans --network : seulement les tests hors ligne.
"""
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
HOME = tempfile.mkdtemp(prefix="me_test_")
os.environ["MEDIAEXTRACT_HOME"] = HOME
os.environ["MEDIAEXTRACT_TOKEN"] = "jeton-test"

import app as app_module  # noqa: E402
from core import settings  # noqa: E402

DL = os.path.join(HOME, "telechargements")
settings.update({"folders": {k: os.path.join(DL, k) for k in ("video", "audio", "image")}, "engine_auto": False, "clipboard_mode": "off", "embed_thumbnail": True})
app_module.start_services()
c = app_module.app.test_client()
H = {"X-ME-Token": "jeton-test"}
NET = "--network" in sys.argv
fails = []


def check(name, cond, detail=""):
    print(("  OK  " if cond else "  ÉCHEC ") + name + (f"  — {detail}" if detail and not cond else ""))
    if not cond:
        fails.append(name)


def wait(pred, timeout=180, step=0.5):
    t = time.time()
    while time.time() - t < timeout:
        v = pred()
        if v:
            return v
        time.sleep(step)
    return None


print("Dossier isolé :", HOME)
check("jeton exigé", c.get("/api/state").status_code == 403)
check("page capturée : jeton exigé", c.get("/api/injected").status_code == 403 and c.post("/api/injected/clear").status_code == 403)
check("autre nom d'hôte refusé", c.get("/", base_url="http://exemple.test:5555").status_code == 403)
check("localhost accepté", c.get("/", base_url="http://localhost:5555").status_code == 200)
check("ping ouvert", c.get("/api/ping").json["app"] == "MediaExtract")
st = c.get("/api/state", headers=H).json
check("état", "settings" in st and st["settings"]["folders"]["video"].startswith(DL))
r = c.post("/api/extract-urls", headers=H, json={"text": "voir https://youtu.be/abc et www.vimeo.com/123, puis https://x.com/a/status/1."})
check("extraction multi-liens", r.json["urls"] == ["https://youtu.be/abc", "https://www.vimeo.com/123", "https://x.com/a/status/1"], r.json)
r = c.post("/api/settings", headers=H, json={"appearance": {"theme": "ocean"}})
check("réglages fusionnés", r.json["settings"]["appearance"]["theme"] == "ocean" and r.json["settings"]["appearance"]["panel_opacity"] == 72)
r = c.post("/api/tutorials", headers=H, json={"title": "Mon tuto", "content": "Étape 1"})
tid = r.json["tutorial"]["id"]
check("tutoriel créé", len(c.get("/api/tutorials", headers=H).json) == 1)
c.post(f"/api/tutorials/{tid}/delete", headers=H)
check("tutoriel supprimé", c.get("/api/tutorials", headers=H).json == [])
check("index rendu", b"MediaExtract" in c.get("/").data)

# ── Plan de sortie : ce qui est annoncé avant de télécharger ──
from core import formats, places  # noqa: E402


def F(i, h=0, vc="none", ac="none", size=0, abr=0, fps=30, lang=None):
    return {"format_id": i, "height": h or None, "width": h * 16 // 9 or None, "vcodec": vc, "acodec": ac, "filesize": size or None, "abr": abr or None,
            "tbr": (size * 8 / 100 / 1000) if size else abr or None, "fps": fps if h else None, "ext": "mp4", "url": "https://x/" + i, "language": lang, "protocol": "https"}


INFO = {"duration": 100, "formats": [
    F("v360", 360, "avc1.4d401e", size=5_000_000), F("v1080", 1080, "avc1.640028", size=40_000_000), F("v1080v", 1080, "vp09.00.40.08", size=25_000_000),
    F("v2160", 2160, "vp09.00.50.08", size=200_000_000), F("a1", ac="mp4a.40.2", size=1_600_000, abr=128), F("a2", ac="opus", size=1_800_000, abr=144)]}


def plan(**k):
    return formats.plan(INFO, k)


p = plan(container="mp4", quality="1080")
check("MP4 1080p : pistes H.264 + AAC, poids exact", (p["format"], p["size"], p["exact"], p["compat"]) == ("v1080+a1", 41_600_000, True, "all"), p)
p = plan(container="mkv", quality="best")
check("MKV maximal : 4K sans conversion", p["level"] == 2160 and p["v_action"] == "copy" and p["container"] == "mkv", p)
p = plan(container="mp4", quality="2160", vcodec="h264")
check("4K en H.264 : conversion annoncée", p["v_action"] == "convert" and p["vcodec"] == "h264" and p["warnings"] and not p["exact"], p)
p = plan(container="mp4", quality="1440")
check("qualité absente : la plus proche, et c'est dit", p["level"] == 1080 and p["notes"], p)
p = plan(content="mute", container="mp4", quality="1080")
check("vidéo sans le son", p["acodec"] == "none" and "+" not in p["format"] and p["size"] == 40_000_000, p)
p = plan(content="audio", container="mp3", abr="320")
check("MP3 320 : poids = débit × durée", abs(p["size"] - 4_000_000) < 200_000 and p["vcodec"] == "none", p)
p = plan(content="audio", container="original")
check("son d'origine : aucune conversion", p["a_action"] == "copy", p)
p = formats.plan(INFO, {"container": "mp4", "quality": "2160"}, 0.1)
check("extrait : réencodage annoncé, poids au prorata", p["v_action"] == "check" and p["notes"] and p["size"] < 21_000_000, p)
check("un débit audio n'est pas une définition d'image", plan(container="mp4", quality="192")["level"] == 2160)
check("vidéo verticale : mesurée par le petit côté", formats.level(1080, 1920) == 1080, formats.level(1080, 1920))
p = formats.plan({"duration": 10, "formats": [F("a", ac="mp4a.40.2", size=100000, abr=128)]}, {"container": "mp4"})
check("lien sans image : son conservé, et c'est dit", p["ok"] and p["warnings"] and p["vcodec"] == "none", p)
check("aucune piste : message clair", not formats.plan({"formats": []}, {})["ok"])
for cont in ("mp4", "mkv", "webm", "mov", "avi"):
    for vc in ("auto", "h264", "h265", "vp9", "av1"):
        for ac in ("auto", "aac", "opus", "mp3"):
            p = plan(container=cont, quality="1080", vcodec=vc, acodec=ac)
            if not p["ok"] or p["size"] <= 0 or p["vcodec"] not in (formats.FITS_V[p["container"]] | {formats.MAKE_V[p["container"]]}):
                check(f"combinaison {cont}/{vc}/{ac}", False, p)
print("  OK   100 combinaisons format/codecs cohérentes" if not any(f.startswith("combinaison") for f in fails) else "")

# ── Dossiers ──
s = settings.get()
check("dossier selon le type", places.folder_for("audio", s).endswith("audio") and places.folder_for("video", s).endswith("video"))
check("dossiers du système par défaut", places.folder_for("audio", {}) != places.folder_for("video", {}), places.folder_for("audio", {}))
absent = "Q:\\Voiture" if os.name == "nt" else "/proc/interdit"
r = c.post("/api/downloads/groups", headers=H, json={"groups": [{"name": "Clé", "folder": absent, "urls": ["https://exemple.invalid/a.mp4"]}]})
check("destination absente refusée avant de commencer", r.status_code >= 400 and "Clé" in r.json["error"], r.json)
check("rien n'a été ajouté", c.get("/api/downloads", headers=H).json == [])
r = c.post("/api/fs/mkdir", headers=H, json={"parent": HOME, "name": "Mon dossier"}).json
check("création de dossier", os.path.isdir(os.path.join(HOME, "Mon dossier")), r)
r = c.post("/api/fs/list", headers=H, json={"path": HOME}).json
check("sélecteur de dossier", any(d["name"] == "Mon dossier" for d in r["dirs"]), r)
check("fichier disparu : message, pas de plantage", c.post("/api/reveal", headers=H, json={"path": os.path.join(HOME, "rien.mp4")}).json.get("message"))

# ── Import Word sans bibliothèque compilée ──
import io  # noqa: E402
import zipfile  # noqa: E402
b = io.BytesIO()
with zipfile.ZipFile(b, "w") as z:
    z.writestr("word/document.xml", "<w:document><w:p><w:r><w:t>Voir https://youtu.be/aaa&amp;t=1</w:t></w:r></w:p><w:p><w:t>fin</w:t></w:p></w:document>")
    z.writestr("word/_rels/document.xml.rels", '<Relationships><Relationship Id="1" Type="x/hyperlink" Target="https://vimeo.com/5"/></Relationships>')
b.seek(0)
r = c.post("/api/import-word", headers=H, data={"file": (b, "liens.docx")}, content_type="multipart/form-data").json
check("liens d'un document Word", [u["url"] for u in r["urls"]] == ["https://youtu.be/aaa&t=1", "https://vimeo.com/5"], r)

import functools
import http.server
import threading
from core import tools as T
clip = os.path.join(HOME, "sans codec.mp4")
subprocess.run([T.ffmpeg_path(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180:d=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", clip], check=True)
quiet = type("H", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None})
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=os.path.dirname(clip)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
from urllib.parse import quote
mute = lambda: {"formats": [{"format_id": "a", "ext": "mp4", "url": f"http://127.0.0.1:{srv.server_port}/{quote(os.path.basename(clip))}", "height": 360}]}
got = T.read_codecs(mute())["formats"][0]
check("codecs non indiqués par le site : lus dans le fichier", got.get("vcodec") == "h264", str(got))
check("jamais lus hors du proxy ou de Tor", "vcodec" not in T.read_codecs(mute(), "socks5h://127.0.0.1:9150")["formats"][0])
srv.shutdown()

# suspendre puis reprendre pendant le démarrage : le téléchargement doit repartir
from core.downloads import get_manager  # noqa: E402
slow = type("S", (quiet,), {"do_GET": lambda h: (time.sleep(.8), quiet.do_GET(h))[1]})
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(slow, directory=os.path.dirname(clip)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
app_module.start_services()
r = c.post("/api/downloads/groups", headers=H, json={"groups": [{"name": "pause", "folder": os.path.join(HOME, "pause"), "options": {"kind": "video", "content": "both", "container": "mp4", "quality": "best"},
                                                             "urls": [f"http://127.0.0.1:{srv.server_port}/{quote(os.path.basename(clip))}"]}]}).json
mine = lambda: next((x for x in c.get("/api/downloads", headers=H).json if x["url"].startswith(f"http://127.0.0.1:{srv.server_port}/")), {})
end = time.time() + 10
while mine().get("status") not in ("starting", "downloading") and time.time() < end:
    time.sleep(.05)
get_manager().pause_all()
get_manager().resume_all()
end = time.time() + 30
while mine().get("status") not in ("done", "error", "paused") and time.time() < end:
    time.sleep(.1)
check("suspendre puis reprendre au démarrage", mine().get("status") == "done", f"{mine().get('status')} {mine().get('error', '')}")
srv.shutdown()

if NET:
    url = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
    r = c.post("/api/analyze", headers=H, json={"url": url}).json
    v = (r.get("videos") or [{}])[0]
    check("analyse YouTube", v.get("title") == "Me at the zoo" and v.get("aid"), r.get("error"))
    o = c.post("/api/plan", headers=H, json={"aid": v.get("aid"), "choice": {"content": "both", "container": "mp4", "quality": "1080"}}).json
    check("prévision YouTube", o["plan"]["ok"] and o["plan"]["size"] > 100000 and o["tiles"], o)
    r = c.post("/api/analyze", headers=H, json={"url": "https://www.youtube.com/playlist?list=PLFgquLnL59alCl_2TQvOiD5Vgm1hCaGSI"}).json
    check("analyse playlist", (r.get("playlist") or {}).get("count", 0) > 3, r.get("error"))
    r = c.post("/api/search", headers=H, json={"q": "me at the zoo", "limit": 5}).json
    check("recherche", r.get("ok") and len(r["results"]) >= 3, r)

    r = c.post("/api/downloads/batch", headers=H, json={"urls": [url], "options": {"container": "mp4", "quality": "360"}}).json
    vid_id = r["items"][0]["id"]
    r = c.post("/api/download", headers=H, json={"url": url, "kind": "audio", "container": "mp3"}).json
    aud_id = r["download_id"]
    seen_progress = []

    def done(i):
        d = c.get(f"/api/download/{i}", headers=H).json
        if d.get("status") == "downloading":
            seen_progress.append((d.get("size_str"), d.get("speed")))
        return d if d.get("status") in ("done", "error", "cancelled") else None
    dv = wait(lambda: done(vid_id))
    da = wait(lambda: done(aud_id))
    check("téléchargement vidéo MP4", dv and dv["status"] == "done" and dv["filepaths"] and dv["filepaths"][0].endswith(".mp4"),
          (dv or {}).get("error"))
    if dv and dv.get("result"):
        prevu, reel = dv["plan"]["size"], dv["result"]["size"]
        check("poids annoncé à 10 % près", abs(prevu - reel) < reel * 0.1, f"{prevu} / {reel}")
        check("vidéo rangée dans le dossier vidéo", os.path.dirname(dv["filepaths"][0]) == os.path.join(DL, "video"), dv["filepaths"])
        check("son rangé dans le dossier musique", da and da["filepaths"] and os.path.dirname(da["filepaths"][0]) == os.path.join(DL, "audio"))
    check("téléchargement audio MP3", da and da["status"] == "done" and da["filepaths"] and da["filepaths"][0].endswith(".mp3"),
          (da or {}).get("error"))
    print("     progression observée :", seen_progress[:3])
    files = c.get("/api/files", headers=H).json["files"]
    check("bibliothèque", len(files) >= 2, files)
    mp4 = dv["filepaths"][0] if dv and dv.get("filepaths") else None
    if mp4:
        r = c.get("/api/library/thumb", headers=H, query_string={"path": mp4})
        check("miniature générée", r.status_code == 200 and r.data[:2] == b"\xff\xd8")
        r = c.get("/api/media", headers={**H, "Range": "bytes=0-99"}, query_string={"path": mp4})
        check("lecture partielle (Range)", r.status_code == 206 and len(r.data) == 100)
        j = c.post("/api/convert", headers=H, json={"filepath": mp4, "format": "gif", "options": {"width": 240}}).json["jobs"][0]
        jg = wait(lambda: next((x for x in c.get("/api/jobs", headers=H).json if x["id"] == j["id"] and x["status"] in ("done", "error")), None))
        check("conversion GIF", jg and jg["status"] == "done", (jg or {}).get("error"))
        j = c.post("/api/compress", headers=H, json={"filepath": mp4, "options": {"target_mb": 0.3}}).json["jobs"][0]
        jc = wait(lambda: next((x for x in c.get("/api/jobs", headers=H).json if x["id"] == j["id"] and x["status"] in ("done", "error")), None))
        check("compression taille cible", jc and jc["status"] == "done", (jc or {}).get("error"))
        if jc and jc.get("output"):
            mb = os.path.getsize(jc["output"]) / 1048576
            check("taille cible respectée (≤ 0,35 Mo)", mb <= 0.35, f"{mb:.2f} Mo")
        n = len(c.get("/api/jobs", headers=H).json)
        c.post(f"/api/jobs/{jg['id']}/delete", headers=H, json={"delete_output": True})
        check("suppression d'un élément d'historique", len(c.get("/api/jobs", headers=H).json) == n - 1)
        c.post("/api/jobs/clear", headers=H, json={"kind": "compress"})
        check("effacement de l'historique compression", not [x for x in c.get("/api/jobs", headers=H).json if x["kind"] == "compress"])
    r = c.post("/api/downloads/clear", headers=H, json={"which": "finished"}).json
    check("effacement des téléchargements terminés", r["cleared"] >= 2)

# conversion en AV1, avec l'encodeur rapide puis avec celui des FFmpeg allégés
from core import tools, transcode  # noqa: E402
for fast in (True, False):
    if fast and not tools.encoder_ok("libsvtav1"):
        continue
    if not fast:
        tools._cache["libsvtav1"] = False
    enc = transcode.video_encoders("av1")[0]
    out = os.path.join(HOME, f"{enc}.mp4")
    transcode.run(["-i", clip, "-t", "1", "-an", *transcode._venc(enc, "av1", 500)], out, 1, lambda p: None, lambda: False)
    check(f"conversion en AV1 ({enc})", os.path.getsize(out) > 1000 and enc == ("libsvtav1" if fast else "libaom-av1"))
tools._cache.pop("libsvtav1", None)

# choix fait dans l'installeur : pas de mise à jour automatique du moteur, lu une seule fois
from core import paths  # noqa: E402
settings.update({"engine_auto": True})
old_dir, paths.APP_DIR = paths.APP_DIR, tempfile.mkdtemp(dir=HOME)
flag = os.path.join(paths.APP_DIR, "moteur-manuel.flag")
open(flag, "w").close()
settings._settings = None
check("installeur : mise à jour automatique refusée", settings.get()["engine_auto"] is False and not os.path.exists(flag))
paths.APP_DIR = old_dir

print()
print("RÉSULTAT :", "tout est OK" if not fails else f"{len(fails)} échec(s) : {fails}")
if not fails and "--keep" not in sys.argv:
    import logging
    import shutil
    logging.shutdown()
    shutil.rmtree(HOME, ignore_errors=True)
sys.exit(1 if fails else 0)
