"""Détection des outils externes : ffmpeg, ffprobe, Node.js/Deno, accélération GPU, Edge."""
import functools
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading

from . import paths

_lock = threading.Lock()
_cache = {}


def _exe(name):
    return name + (".exe" if os.name == "nt" else "")


def _candidates_ffmpeg():
    dirs = [
        os.path.join(paths.APP_DIR, "bin"),
        os.path.join(paths.APP_DIR, "ffmpeg", "bin"),
        os.path.join(paths.APP_DIR, "ffmpeg"),
        paths.FFMPEG_DIR,
        os.path.join(paths.FFMPEG_DIR, "bin"),
    ]
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        # FFmpeg installé par winget (gyan.dev)
        dirs += glob.glob(os.path.join(local, "Microsoft", "WinGet", "Packages", "Gyan.FFmpeg*", "*", "bin"))
        dirs += glob.glob(os.path.join(local, "Microsoft", "WinGet", "Links"))
    return dirs


def ffmpeg_path():
    with _lock:
        if "ffmpeg" in _cache:
            return _cache["ffmpeg"]
    # La version livrée avec le programme d'abord : comportement identique sur tous les ordinateurs.
    own = os.path.join(paths.APP_DIR, "bin", _exe("ffmpeg"))
    found = own if os.path.isfile(own) else shutil.which("ffmpeg")
    if not found:
        for d in _candidates_ffmpeg():
            p = os.path.join(d, _exe("ffmpeg"))
            if os.path.isfile(p):
                found = p
                break
    with _lock:
        _cache["ffmpeg"] = found
    return found


def ffprobe_path():
    ff = ffmpeg_path()
    if ff:
        p = os.path.join(os.path.dirname(ff), _exe("ffprobe"))
        if os.path.isfile(p):
            return p
    return shutil.which("ffprobe")


def ffmpeg_dir():
    ff = ffmpeg_path()
    return os.path.dirname(ff) if ff else None


def node_path():
    return shutil.which("node")


def deno_path():
    here = os.path.dirname(sys.executable)
    for cand in (os.path.join(paths.APP_DIR, "bin", _exe("deno")), os.path.join(here, _exe("deno")), shutil.which("deno") or "",
                 os.path.join(os.path.expanduser("~"), ".deno", "bin", _exe("deno"))):
        if os.path.isfile(cand):
            return cand
    return None


def js_runtimes():
    """Moteurs JavaScript pour yt-dlp (obligatoires pour YouTube depuis fin 2025)."""
    rt = {}
    if deno_path():
        rt["deno"] = {"path": deno_path()}
    if node_path():
        rt["node"] = {"path": node_path()}
    return rt


def edge_path():
    if sys.platform != "win32":
        return None
    candidates = [
        os.path.join(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"), "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(os.environ.get("PROGRAMFILES", r"C:\Program Files"), "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def chrome_path():
    if sys.platform == "win32":
        for base in (os.environ.get("PROGRAMFILES", ""), os.environ.get("PROGRAMFILES(X86)", ""), os.environ.get("LOCALAPPDATA", "")):
            p = os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")
            if base and os.path.isfile(p):
                return p
        return None
    if sys.platform == "darwin":
        p = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        return p if os.path.isfile(p) else None
    for n in ("google-chrome", "google-chrome-stable", "microsoft-edge", "microsoft-edge-stable", "chromium", "chromium-browser", "brave-browser", "vivaldi"):
        p = shutil.which(n)
        if p:
            return p
    return None


def _run(cmd, timeout=20):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return -1, str(e)


@functools.lru_cache(maxsize=1)
def ffmpeg_version():
    ff = ffmpeg_path()
    if not ff:
        return None
    code, out = _run([ff, "-hide_banner", "-version"])
    m = re.search(r"ffmpeg version (\S+)", out)
    return m.group(1) if m else None


@functools.lru_cache(maxsize=1)
def node_version():
    n = node_path()
    if not n:
        return None
    code, out = _run([n, "--version"])
    return out.strip() or None


_codecs = {}


def read_codecs(info, proxy=""):
    """Certains sites ne disent pas leurs codecs : lire l'en-tête d'une piste par type de fichier évite d'annoncer une conversion inutile."""
    fp = ffprobe_path()
    fmts = (info or {}).get("formats") or ([info] if (info or {}).get("url") else [])
    blank = [f for f in fmts if f.get("vcodec") in (None, "", "unknown") and str(f.get("url") or "").startswith("http") and not f.get("has_drm")]
    if not fp or proxy or not blank or (info or {}).get("is_live"):      # jamais hors du proxy ou de Tor
        return info
    for ext in list(dict.fromkeys(f.get("ext") for f in blank))[:2]:
        same = [f for f in blank if f.get("ext") == ext]
        ref = max(same, key=lambda f: f.get("height") or 0)
        key = ref["url"].split("?")[0]
        if key not in _codecs:
            head = "".join(f"{k}: {v}\r\n" for k, v in (ref.get("http_headers") or {}).items() if k.lower() in ("user-agent", "referer"))
            code, out = _run([fp, "-v", "error", "-rw_timeout", "8000000", *(["-headers", head] if head else []), "-print_format", "json",
                              "-show_entries", "stream=codec_type,codec_name:stream_disposition=attached_pic", ref["url"]], timeout=10)
            try:
                st = json.loads(out[out.index("{"):]).get("streams", [])
            except Exception:
                st = []
            pick = lambda t: next((s.get("codec_name") for s in st if s.get("codec_type") == t and not (s.get("disposition") or {}).get("attached_pic")), "none")
            if len(_codecs) > 300:
                _codecs.clear()
            _codecs[key] = (pick("video"), pick("audio")) if st else None
        got = _codecs[key]
        if got:
            for f in same:
                f["vcodec"] = got[0]
                if f.get("acodec") in (None, "", "unknown"):
                    f["acodec"] = got[1]
    return info


def probe(path):
    """Métadonnées d'un fichier média (durée, dimensions, codecs)."""
    fp = ffprobe_path()
    if not fp:
        return _probe_ffmpeg(path)
    code, out = _run([fp, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path], timeout=30)
    try:
        data = json.loads(out[out.index("{"):])
    except Exception:
        return {}
    fmt = data.get("format", {})
    info = {"duration": float(fmt.get("duration") or 0), "bitrate": int(fmt.get("bit_rate") or 0), "size": int(fmt.get("size") or 0)}
    for s in data.get("streams", []):
        if s.get("codec_type") == "video" and "width" not in info and s.get("disposition", {}).get("attached_pic") != 1:
            info.update({"width": s.get("width"), "height": s.get("height"), "vcodec": s.get("codec_name"),
                         "fps": _fps(s.get("avg_frame_rate"))})
        elif s.get("codec_type") == "audio" and "acodec" not in info:
            info.update({"acodec": s.get("codec_name"), "abitrate": int(s.get("bit_rate") or 0)})
    return info


def _probe_ffmpeg(path):
    """Sonde de secours quand ffprobe est absent : lit l'en-tête affiché par ffmpeg."""
    ff = ffmpeg_path()
    if not ff:
        return {}
    _, out = _run([ff, "-hide_banner", "-i", path], timeout=30)
    info = {"duration": 0, "bitrate": 0, "size": os.path.getsize(path)}
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    if m:
        info["duration"] = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    for line in out.splitlines():
        v = re.search(r"Stream #.*?Video: (\w+).*?, (\d{2,5})x(\d{2,5})", line)
        if v and "attached pic" not in line and "vcodec" not in info:
            f = re.search(r"([\d.]+) fps", line)
            info.update(vcodec=v[1], width=int(v[2]), height=int(v[3]), fps=float(f[1]) if f else 0)
        a = re.search(r"Stream #.*?Audio: (\w+)", line)
        if a and "acodec" not in info:
            b = re.search(r"(\d+) kb/s", line)
            info.update(acodec=a[1], abitrate=int(b[1]) * 1000 if b else 0)
    return info


def _fps(rate):
    try:
        a, b = rate.split("/")
        return round(int(a) / int(b), 2) if int(b) else 0
    except Exception:
        return 0


def encoder_ok(enc):
    """Teste réellement un encodeur (une carte graphique peut l'annoncer sans savoir l'utiliser)."""
    with _lock:
        if enc in _cache:
            return _cache[enc]
    ff = ffmpeg_path()
    ok = bool(ff) and _run([ff, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=256x256:d=0.2",
                            "-c:v", enc, "-f", "null", "-"], timeout=15)[0] == 0
    with _lock:
        _cache[enc] = ok
    return ok


def hw_encoders():
    """Teste réellement les encodeurs matériels H.264 disponibles (NVIDIA, Intel, AMD)."""
    with _lock:
        if "hw" in _cache:
            return _cache["hw"]
    ff = ffmpeg_path()
    found = []
    if ff:
        for name, enc in (("nvenc", "h264_nvenc"), ("qsv", "h264_qsv"), ("amf", "h264_amf")):
            code, _ = _run([ff, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=256x256:d=0.2",
                            "-c:v", enc, "-f", "null", "-"], timeout=15)
            if code == 0:
                found.append(name)
    with _lock:
        _cache["hw"] = found
    return found


def status():
    from . import engine
    return {
        "ffmpeg": ffmpeg_path(),
        "ffmpeg_version": ffmpeg_version(),
        "ffprobe": ffprobe_path(),
        "node": node_path(),
        "node_version": node_version(),
        "deno": deno_path(),
        "edge": edge_path(),
        "ytdlp_version": engine.version(),
        "python": sys.version.split()[0],
        "python_exe": sys.executable,
    }


def python_console_exe():
    """python.exe à côté de pythonw.exe (pour pip)."""
    exe = sys.executable
    d = os.path.dirname(exe)
    cand = os.path.join(d, "python.exe")
    return cand if os.path.isfile(cand) else exe
