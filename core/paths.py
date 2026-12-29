"""Emplacements de MediaExtract (données, journaux, ressources)."""
import os
import sys

# Code source (ou dossier temporaire PyInstaller)
if getattr(sys, "frozen", False):
    RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    RES_DIR = APP_DIR

TEMPLATES_DIR = os.path.join(RES_DIR, "templates")
STATIC_DIR = os.path.join(RES_DIR, "static")


def _default_home():
    # MEDIAEXTRACT_HOME permet un lancement isolé (tests) sans toucher aux vraies données.
    env = os.environ.get("MEDIAEXTRACT_HOME")
    if env:
        return env
    # Version portable : tout reste à côté du programme (clé USB), rien n'est écrit sur l'ordinateur.
    if os.path.isfile(os.path.join(APP_DIR, "portable.flag")):
        return os.path.join(os.path.dirname(APP_DIR), "Donnees")
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    else:
        base = os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "MediaExtract")


HOME = _default_home()
LOG_DIR = os.path.join(HOME, "logs")
CACHE_DIR = os.path.join(HOME, "cache")
THUMB_DIR = os.path.join(CACHE_DIR, "thumbs")
COOKIE_DIR = os.path.join(HOME, "cookies")
BG_DIR = os.path.join(HOME, "backgrounds")
EDGE_PROFILE = os.path.join(HOME, "edge-profile")
ENGINE_DIR = os.path.join(HOME, "engine")
FFMPEG_DIR = os.path.join(HOME, "ffmpeg")

SETTINGS_FILE = os.path.join(HOME, "settings.json")
DL_HISTORY_FILE = os.path.join(HOME, "history_downloads.json")
JOBS_FILE = os.path.join(HOME, "history_jobs.json")
SUBS_FILE = os.path.join(HOME, "subscriptions.json")
TUTORIALS_FILE = os.path.join(HOME, "tutorials.json")
ARCHIVE_FILE = os.path.join(HOME, "archive.txt")
INSTANCE_FILE = os.path.join(HOME, "instance.json")
LOG_FILE = os.path.join(LOG_DIR, "mediaextract.log")

# Ancienne configuration (v1) — migrée au premier démarrage
LEGACY_CONFIG = os.path.join(os.path.expanduser("~"), ".mediaextract_config.json")

for _d in (HOME, LOG_DIR, CACHE_DIR, THUMB_DIR, COOKIE_DIR, BG_DIR, ENGINE_DIR):
    os.makedirs(_d, exist_ok=True)
