"""Abonnements : surveille des chaînes / playlists et télécharge automatiquement les nouveautés."""
import logging
import threading
import time
import uuid

from . import events, paths, settings
from .downloads import clean_error, flat_entries, get_manager
from .store import load_json, save_json

log = logging.getLogger("subs")
_lock = threading.RLock()
_subs = None


def _all():
    global _subs
    with _lock:
        if _subs is None:
            _subs = load_json(paths.SUBS_FILE, list)
        return _subs


def _save():
    with _lock:
        save_json(paths.SUBS_FILE, _all())


def _public(s):
    return {k: v for k, v in s.items() if k != "known"}


def list_subs():
    with _lock:
        return [dict(_public(s), known_count=len(s.get("known", []))) for s in _all()]


def add(url, preset=None, interval_h=6, auto=True, backlog=0):
    entries, title = flat_entries(_videos_url(url), limit=30)
    sub = {
        "id": uuid.uuid4().hex[:10], "url": url, "title": title, "preset": preset or settings.get()["active_preset"],
        "interval_h": max(1, int(interval_h)), "auto": bool(auto), "enabled": True,
        "last_check": time.time(), "last_new": 0, "new_total": 0, "error": "",
        "thumbnail": entries[0]["thumbnail"] if entries else "",
        "known": [e["id"] for e in entries],
        "latest": entries[:6],
    }
    with _lock:
        _all().append(sub)
        _save()
    if backlog:
        mgr = get_manager()
        for e in entries[: int(backlog)]:
            mgr.add(e["url"], {"preset": sub["preset"], "title": e["title"], "thumbnail": e["thumbnail"], "group": title}, "subscription")
    return _public(sub)


def update(sub_id, patch):
    with _lock:
        for s in _all():
            if s["id"] == sub_id:
                for k in ("preset", "interval_h", "auto", "enabled", "title"):
                    if k in patch:
                        s[k] = patch[k]
                _save()
                return _public(s)
    return None


def remove(sub_id):
    with _lock:
        before = len(_all())
        _all()[:] = [s for s in _all() if s["id"] != sub_id]
        _save()
        return len(_all()) < before


def _videos_url(url):
    u = url.rstrip("/")
    if "youtube.com/@" in u and not u.split("/")[-1] in ("videos", "shorts", "streams"):
        return u + "/videos"
    return url


def check(sub_id=None):
    """Vérifie un abonnement (ou tous). Retourne le nombre de nouveautés."""
    total = 0
    with _lock:
        targets = [s for s in _all() if (sub_id is None or s["id"] == sub_id)]
    for s in targets:
        try:
            entries, _ = flat_entries(_videos_url(s["url"]), limit=20)
            known = set(s.get("known", []))
            new = [e for e in entries if e["id"] and e["id"] not in known]
            with _lock:
                s["known"] = list(known | {e["id"] for e in entries})[-500:]
                s["last_check"] = time.time()
                s["latest"] = entries[:6]
                s["error"] = ""
                if new:
                    s["last_new"] = time.time()
                    s["new_total"] = s.get("new_total", 0) + len(new)
            if new:
                total += len(new)
                if s.get("auto", True):
                    mgr = get_manager()
                    for e in reversed(new):
                        mgr.add(e["url"], {"preset": s.get("preset"), "title": e["title"], "thumbnail": e["thumbnail"],
                                           "group": s["title"]}, "subscription")
                events.toast(f"{len(new)} nouveauté(s) sur « {s['title']} »" + (" — téléchargement lancé" if s.get("auto", True) else ""), "success")
        except Exception as e:
            with _lock:
                s["error"] = clean_error(e)[:300]
                s["last_check"] = time.time()
    _save()
    events.publish("subscriptions", list_subs())
    return total


def _loop():
    time.sleep(45)
    while True:
        try:
            if settings.get().get("subs_enabled", True):
                now = time.time()
                with _lock:
                    due = [s["id"] for s in _all() if s.get("enabled", True) and now - s.get("last_check", 0) >= s.get("interval_h", 6) * 3600]
                for sid in due:
                    check(sid)
        except Exception:
            log.exception("boucle abonnements")
        time.sleep(60)


def start():
    threading.Thread(target=_loop, name="subs", daemon=True).start()
