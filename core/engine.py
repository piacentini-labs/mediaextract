"""
Moteur yt-dlp à jour, sans pip : la roue officielle est prise sur PyPI, vérifiée (SHA-256), rangée dans le
dossier de données et chargée à la place de la version livrée si elle est plus récente.

Pourquoi : les sites changent sans cesse. Un moteur de quatre mois ne lisait plus certaines vidéos YouTube.
Fonctionne à l'identique en version installée, portable, Windows et Linux (rien n'est écrit dans le programme).
"""
import hashlib
import importlib
import importlib.util
import io
import logging
import os
import re
import shutil
import sys
import threading
import time
import zipfile

from . import paths
from .store import load_json, save_json

log = logging.getLogger("engine")
STATE = os.path.join(paths.ENGINE_DIR, "etat.json")
_lock = threading.Lock()
mod = None                # le module yt_dlp actif
pending = False           # une version plus récente attend que la file soit vide


def _key(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4])


def _version_at(folder):
    try:
        with open(os.path.join(folder, "yt_dlp", "version.py"), encoding="utf-8") as f:
            return re.search(r"__version__\s*=\s*'([^']+)'", f.read()).group(1)
    except Exception:
        return ""


def _local():
    st = load_json(STATE, dict)
    d = os.path.join(paths.ENGINE_DIR, st.get("version", "-"))
    return (d, _version_at(d)) if os.path.isdir(d) else ("", "")


def _load():
    """Importe yt-dlp : version du dossier de données si elle est plus récente que celle livrée."""
    sys.path[:] = [p for p in sys.path if not p.startswith(paths.ENGINE_DIR)]
    spec = importlib.util.find_spec("yt_dlp")
    bundled = _version_at(os.path.dirname(os.path.dirname(spec.origin))) if spec and spec.origin else ""
    d, v = _local()
    if v and _key(v) > _key(bundled):
        sys.path.insert(0, d)
        try:
            return _import()
        except Exception:
            log.exception("moteur %s inutilisable : retour à la version livrée", v)
            sys.path.remove(d)
            _forget()
            shutil.rmtree(d, ignore_errors=True)
    return _import()


def _forget():
    # yt-dlp enveloppe une expression de urllib3 à chaque import : sans la remettre, le second import casse toutes les requêtes
    url = sys.modules.get("urllib3.util.url")
    while hasattr(getattr(url, "_PERCENT_RE", None), "re"):
        url._PERCENT_RE = url._PERCENT_RE.re
    for k in [k for k in sys.modules if k.split(".")[0] in ("yt_dlp", "yt_dlp_ejs")]:
        del sys.modules[k]
    importlib.invalidate_caches()


def _import():
    m = importlib.import_module("yt_dlp")
    importlib.import_module("yt_dlp.extractor").gen_extractor_classes()
    return m


def version():
    return mod.version.__version__


def reload():
    """Bascule sur la version la plus récente sans redémarrer (à appeler quand rien ne télécharge)."""
    global mod, pending
    with _lock:
        _forget()
        mod = _load()
        pending = False
        log.info("moteur actif : %s", version())
    return version()


def _get(url):
    import requests
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return r


def _wheel(project, ver=None):
    data = _get(f"https://pypi.org/pypi/{project}/{ver + '/' if ver else ''}json").json()
    for f in data["urls"]:
        if f["filename"].endswith("-py3-none-any.whl"):
            return data["info"], f
    raise RuntimeError(f"{project} : paquet introuvable")


def _install(f, dest):
    raw = _get(f["url"]).content
    if hashlib.sha256(raw).hexdigest() != f["digests"]["sha256"]:
        raise RuntimeError("Fichier du moteur altéré pendant le transfert : mise à jour annulée.")
    zipfile.ZipFile(io.BytesIO(raw)).extractall(dest)


def update(force=False):
    """Vérifie et installe la dernière version. Renvoie {'updated', 'version'}."""
    global pending
    info, f = _wheel("yt-dlp")
    new = info["version"]
    st = load_json(STATE, dict)
    st["checked"] = time.time()
    if _key(new) <= _key(version()) and not force:
        save_json(STATE, st)
        return {"updated": False, "version": version()}
    low = re.search(r">=\s*([\d.]+)", info.get("requires_python") or "")
    if low and _key(low.group(1)) > sys.version_info[:3]:
        save_json(STATE, st)                         # cette version ne marcherait pas avec le Python de cet ordinateur
        log.warning("yt-dlp %s demande Python %s : mise à jour ignorée", new, low.group(1))
        return {"updated": False, "version": version()}
    dest = os.path.join(paths.ENGINE_DIR, new)
    if _version_at(dest) != new:
        tmp = dest + ".tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        _install(f, tmp)
        need = next((m.group(1) for r in info.get("requires_dist") or [] if (m := re.match(r"yt-dlp-ejs==([\w.]+)", r))), None)
        _install(_wheel("yt-dlp-ejs", need)[1], tmp)
        shutil.rmtree(dest, ignore_errors=True)
        os.replace(tmp, dest)
    st["version"] = new
    save_json(STATE, st)
    pending = True
    for old in os.listdir(paths.ENGINE_DIR):
        p = os.path.join(paths.ENGINE_DIR, old)
        if os.path.isdir(p) and old != new and not any(x.startswith(p) for x in sys.path):
            shutil.rmtree(p, ignore_errors=True)
    return {"updated": True, "version": new}


def due(hours=20):
    return time.time() - (load_json(STATE, dict).get("checked") or 0) > hours * 3600


mod = _load()
