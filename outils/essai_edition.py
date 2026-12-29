#!/usr/bin/env python3
"""Essaie une édition comme le ferait une personne : lancement, moteurs, conversion, téléchargement, arrêt.

Usage : python essai_edition.py --donnees DOSSIER [--sans-reseau] -- COMMANDE...
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

i = sys.argv.index("--")
opts, cmd = sys.argv[1:i], sys.argv[i + 1:]
home = os.path.expanduser(opts[opts.index("--donnees") + 1])
net = "--sans-reseau" not in opts
inst_file = os.path.join(home, "instance.json")
if os.path.exists(inst_file):
    sys.exit(f"MediaExtract tourne déjà avec {home}")
fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("  OK    " if ok else "  ÉCHEC ") + name + (f" : {detail}" if detail else ""), flush=True)


def wait(f, t):
    end = time.time() + t
    while time.time() < end:
        try:
            v = f()
        except Exception:
            v = None
        if v:
            return v
        time.sleep(.4)


t0 = time.time()
subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
inst = wait(lambda: json.load(open(inst_file, encoding="utf-8")), 60)
if not inst:
    log = os.path.join(home, "logs", "mediaextract.log")
    sys.exit("  ÉCHEC démarrage\n" + (open(log, encoding="utf-8").read()[-3000:] if os.path.exists(log) else "aucun journal"))


def api(path, data=None, timeout=40):
    r = urllib.request.Request(f"http://127.0.0.1:{inst['port']}{path}", json.dumps(data).encode() if data is not None else None,
                               {"X-ME-Token": inst["token"], "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))


tmp = tempfile.mkdtemp(prefix="essai_me_")
try:
    check("démarrage", True, f"{time.time() - t0:.1f} s, version {inst['version']}")
    page = urllib.request.urlopen(f"http://127.0.0.1:{inst['port']}/", timeout=20).read()
    check("interface servie", b"MediaExtract" in page)
    e = api("/api/engines")
    check("yt-dlp", bool(e["ytdlp_version"]), e["ytdlp_version"])
    check("FFmpeg", bool(e["ffmpeg_version"]), f"{e['ffmpeg_version']} ({e['ffmpeg']})")
    check("Deno", bool(e["deno"]), e["deno"])
    print("        Python", e["python"])
    encs = set(subprocess.run([e["ffmpeg"], "-hide_banner", "-encoders"], capture_output=True, text=True).stdout.split())
    lack = {"libx264", "libx265", "libvpx-vp9", "wmv2", "aac", "libmp3lame", "libopus", "libvorbis", "flac", "alac", "wmav2", "pcm_s16le", "gif"} - encs
    check("encodeurs", not lack and bool(encs & {"libsvtav1", "libaom-av1"}), "manquants : " + ", ".join(sorted(lack)) if lack else "complets")
    clip = os.path.join(tmp, "clip.mp4")
    subprocess.run([e["ffmpeg"], "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:d=2", "-f", "lavfi", "-i", "sine=d=2", "-shortest", clip],
                   check=True, capture_output=True)
    j = api("/api/convert", {"filepath": clip, "format": "mp3", "folder": tmp})["jobs"][0]
    j = wait(lambda: next((x for x in api("/api/jobs") if x["id"] == j["id"] and x["status"] in ("done", "error")), None), 40) or {}
    check("conversion MP4 → MP3", j.get("status") == "done", j.get("error", ""))
    if net:
        url = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
        r = api("/api/downloads/groups", {"groups": [
            {"name": "v", "folder": os.path.join(tmp, "v"), "urls": [url], "options": {"kind": "video", "content": "both", "container": "mkv", "quality": "best"}},
            {"name": "a", "folder": os.path.join(tmp, "a"), "urls": [url], "options": {"kind": "audio", "content": "audio", "container": "mp3", "quality": "192", "abr": "192"}}]})
        end = wait(lambda: (lambda l: l if len(l) == r["count"] and all(x["status"] in ("done", "error") for x in l) else None)(
            [x for x in api("/api/downloads") if tmp in (x.get("folder") or "")]), 90) or []
        check("téléchargements terminés", len(end) == 2)
        for x in end:
            res = x.get("result") or {}
            check(f"YouTube → {res.get('container', '?')}", x["status"] == "done" and bool(res.get("size")),
                  x.get("error") or f"{res.get('vcodec')} + {res.get('acodec')}, {res.get('size')} octets")
finally:
    try:
        api("/api/app/quit", {})
    except Exception:
        pass
check("arrêt propre", bool(wait(lambda: not os.path.exists(inst_file), 20)))
print("RÉSULTAT :", "édition valide" if not fails else f"{fails} échec(s)")
sys.exit(bool(fails))
