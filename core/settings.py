"""Réglages de MediaExtract : valeurs par défaut, préréglages, migration v1."""
import copy
import os
import threading
import uuid

from . import paths, places
from .store import load_json, save_json

DEFAULT_PRESETS = [
    {"id": "hd", "name": "Vidéo HD", "icon": "film", "kind": "video", "container": "mp4", "quality": "1080",
     "desc": "MP4 1080p, lisible partout"},
    {"id": "best", "name": "Qualité maximale", "icon": "sparkles", "kind": "video", "container": "mkv", "quality": "best",
     "desc": "Jusqu'à 4K/8K, pistes d'origine"},
    {"id": "mobile", "name": "Mobile léger", "icon": "phone", "kind": "video", "container": "mp4", "quality": "480",
     "desc": "MP4 480p, petits fichiers"},
    {"id": "mp3", "name": "Musique MP3", "icon": "music", "kind": "audio", "container": "mp3", "quality": "320",
     "desc": "MP3 320 kb/s + pochette + tags"},
    {"id": "flac", "name": "Audio sans perte", "icon": "disc", "kind": "audio", "container": "flac", "quality": "best",
     "desc": "FLAC, qualité studio"},
]

DEFAULTS = {
    "version": 2,
    "first_run_done": False,
    "mode": "simple",                 # simple | pro
    "folder_mode": "type",            # type : son → Musique, image → Images, vidéo → Vidéos | single : un seul dossier
    "folders": {"video": "", "audio": "", "image": ""},     # vide = dossier du système
    "download_folder": "",            # dossier unique (folder_mode = single)
    "last_choice": {},                # derniers choix de l'écran Télécharger
    "engine_auto": True,              # tenir le moteur yt-dlp à jour tout seul
    "favorites": [],
    "recent_dirs": [],
    "active_preset": "hd",
    "presets": DEFAULT_PRESETS,

    # Téléchargements
    "max_concurrent": 3,
    "fragments": 4,                   # fragments simultanés (accélère HLS/DASH)
    "rate_limit_kb": 0,               # 0 = illimité
    "retries": 10,
    "compat_h264": True,              # privilégier H.264/AAC (lisible partout, pas de ré-encodage)
    "filename_template": "%(title)s",
    "organize": "none",               # none | platform | channel | playlist | date
    "playlist_subfolder": True,
    "use_archive": False,             # ne jamais retélécharger deux fois la même vidéo
    "skip_existing": False,           # False : un homonyme devient « Titre (2) » au lieu d'être ignoré
    "keep_partial_on_cancel": False,

    # Post-traitement
    "embed_metadata": True,
    "embed_thumbnail": True,
    "embed_chapters": True,
    "subtitles": False,
    "subtitle_langs": "fr,en",
    "auto_subtitles": True,
    "embed_subtitles": True,
    "sponsorblock": False,
    "sponsorblock_categories": ["sponsor", "selfpromo", "interaction"],
    "split_chapters": False,
    "audio_quality": "320",

    # Réseau & comptes
    "cookies_source": "builtin",      # none | builtin | chrome | firefox | edge | brave | file
    "cookies_file": "",
    "proxy": "",
    "use_tor": False,
    "tor_port": 9150,
    "user_agent": "",

    # Presse-papiers
    "clipboard_mode": "notify",       # off | notify | auto
    # Notifications
    "notify_sound": True,
    "notify_windows": True,
    "finish_after_close": True,       # continuer les téléchargements après fermeture de la fenêtre

    # Conversions
    "jobs_output": "same",            # same (à côté du fichier) | downloads
    "hw_accel": "auto",               # auto | none | nvenc | qsv | amf

    # Abonnements
    "subs_enabled": True,

    # Apparence
    "appearance": {
        "theme": "aurore",
        "accent": "",
        "background": "aurora",       # none | aurora | nebula | waves | grid | bokeh | bing | custom
        "background_image": "",
        "bg_dim": 35,
        "bg_blur": 0,
        "panel_opacity": 72,
        "glass_blur": 18,
        "radius": 14,
        "density": "comfortable",
        "font_scale": 100,
        "animations": True,
        "sidebar_compact": False,
    },
    "help_notes": True,
}

_lock = threading.RLock()
_settings = None


def _merge(defaults, data):
    out = copy.deepcopy(defaults)
    for k, v in (data or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def _migrate_v1(data):
    legacy = load_json(paths.LEGACY_CONFIG, {})
    if legacy:
        for key in ("download_folder", "favorites", "recent_dirs"):
            if legacy.get(key) and not data.get(key):
                data[key] = legacy[key]
    return data


def get():
    global _settings
    with _lock:
        if _settings is None:
            raw = load_json(paths.SETTINGS_FILE, {})
            if not raw:
                if os.environ.get("MEDIAEXTRACT_HOME"):
                    # Lancement isolé (tests) : jamais les vrais dossiers de l'utilisateur
                    raw = {}
                else:
                    raw = _migrate_v1({})
            if raw and "folder_mode" not in raw:
                # Ancien réglage : le dossier par défaut devient « par type » ; un dossier choisi à la main est respecté.
                old = os.path.join(os.path.expanduser("~"), "MediaExtractDownloads")
                same = os.path.normcase(raw.get("download_folder") or old) == os.path.normcase(old)
                raw["folder_mode"] = "type" if same else "single"
                if same:
                    raw["download_folder"] = ""
            _settings = _merge(DEFAULTS, raw)
            flag = os.path.join(paths.APP_DIR, "moteur-manuel.flag")
            if os.path.isfile(flag):              # refus de la mise à jour automatique, coché dans l'installeur
                _settings["engine_auto"] = False
                try:
                    os.remove(flag)
                except OSError:
                    pass
            save_json(paths.SETTINGS_FILE, _settings)
        return _settings


def main_folder():
    """Dossier à ouvrir par défaut."""
    return places.folder_for("video", get())


def update(patch):
    """Fusionne un dictionnaire partiel dans les réglages et sauvegarde."""
    with _lock:
        s = get()
        merged = _merge(s, patch)
        if "last_choice" in patch:
            merged["last_choice"] = patch["last_choice"]
        s.clear()
        s.update(merged)
        save_json(paths.SETTINGS_FILE, s)
        return s


def save():
    with _lock:
        save_json(paths.SETTINGS_FILE, get())


def reset(section=None):
    global _settings
    with _lock:
        s = get()
        if section == "appearance":
            s["appearance"] = copy.deepcopy(DEFAULTS["appearance"])
        elif section == "presets":
            s["presets"] = copy.deepcopy(DEFAULT_PRESETS)
            s["active_preset"] = DEFAULT_PRESETS[0]["id"]
        else:
            keep = {k: s.get(k) for k in ("folder_mode", "folders", "download_folder", "favorites", "recent_dirs", "first_run_done")}
            _settings = _merge(DEFAULTS, keep)
        save_json(paths.SETTINGS_FILE, _settings)
        return _settings


def add_recent(folder):
    with _lock:
        s = get()
        if (s.get("recent_dirs") or [None])[0] == folder:
            return
        rec = [d for d in s.get("recent_dirs", []) if d != folder]
        rec.insert(0, folder)
        s["recent_dirs"] = rec[:10]
        save_json(paths.SETTINGS_FILE, s)


def preset(preset_id=None):
    s = get()
    pid = preset_id or s.get("active_preset")
    for p in s.get("presets", []):
        if p.get("id") == pid:
            return p
    return (s.get("presets") or DEFAULT_PRESETS)[0]


def new_id():
    return uuid.uuid4().hex[:12]
