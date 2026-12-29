"""
Presse-papiers intelligent : détecte les liens vidéo copiés (même quand MediaExtract
est en arrière-plan) et propose de les télécharger en un clic — ou les télécharge
automatiquement selon le réglage.
"""
import logging
import re
import sys
import threading
import time

from . import events, settings

log = logging.getLogger("clipboard")
_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)
_seen = []
_last_detect = {"urls": [], "ts": 0}


def _read_clipboard_text():
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    user32.GetClipboardData.restype = wintypes.HANDLE
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    CF_UNICODETEXT = 13
    if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
        return ""
    for _ in range(5):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return ""
    try:
        h = user32.GetClipboardData(CF_UNICODETEXT)
        if not h:
            return ""
        p = kernel32.GlobalLock(h)
        if not p:
            return ""
        try:
            return ctypes.wstring_at(p)[:20000]
        finally:
            kernel32.GlobalUnlock(h)
    finally:
        user32.CloseClipboard()


def last_detection():
    return dict(_last_detect)


def _loop(on_auto):
    import ctypes
    from .analyze import is_media_url
    seq = ctypes.windll.user32.GetClipboardSequenceNumber
    last = seq()
    while True:
        time.sleep(0.8)
        try:
            mode = settings.get().get("clipboard_mode", "notify")
            cur = seq()
            if cur == last:
                continue
            last = cur
            if mode == "off":
                continue
            text = _read_clipboard_text()
            urls = []
            for u in _URL_RE.findall(text or ""):
                u = u.rstrip(").,;]")
                if u not in urls and u not in _seen and is_media_url(u):
                    urls.append(u)
            if not urls:
                continue
            _seen.extend(urls)
            del _seen[:-200]
            _last_detect.update(urls=urls, ts=time.time())
            if mode == "auto":
                on_auto(urls)
                events.toast(f"Presse-papiers : {len(urls)} lien(s) ajouté(s) à la file", "success")
            else:
                events.publish("clipboard", {"urls": urls})
        except Exception:
            log.exception("presse-papiers")
            time.sleep(2)


def start(on_auto):
    if sys.platform != "win32":
        return
    threading.Thread(target=_loop, args=(on_auto,), name="clipboard", daemon=True).start()
