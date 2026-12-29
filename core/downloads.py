"""
Gestionnaire de téléchargements MediaExtract.

- File d'attente avec N téléchargements simultanés (réglable)
- Progression en direct : octets reçus / taille totale, vitesse, temps restant, phase
- Pause / reprise (les fichiers .part sont conservés), annulation, nouvel essai
- Playlists développées en éléments individuels (progression par vidéo)
- Options avancées construites via le propre analyseur de yt-dlp (ordre des
  post-traitements identique à la ligne de commande officielle)
- Historique persistant entre les sessions
"""
import collections
import glob
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from urllib.parse import urlparse

import requests

from . import engine, events, formats, paths, places, settings, tools, transcode
from .store import load_json, save_json

log = logging.getLogger("downloads")

AUDIO_FORMATS = {"mp3", "m4a", "aac", "opus", "flac", "wav", "ogg", "alac"}
VIDEO_REMUX = {"mp4", "mkv", "webm", "mov"}
VIDEO_RECODE = {"avi", "flv", "wmv", "3gp"}
ACTIVE = ("queued", "starting", "downloading", "processing", "waiting")
FINISHED = ("done", "error", "cancelled")
HISTORY_MAX = 600

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/140.0.0.0 Safari/537.36")


def _stop():
    """Interruption comprise par yt-dlp (classe du moteur actif, qui peut changer après une mise à jour)."""
    return engine.mod.utils.DownloadCancelled("arrêt demandé")


def human_size(b):
    if not b:
        return ""
    b = float(b)
    for u in ("o", "Ko", "Mo", "Go"):
        if b < 1024:
            return f"{b:.0f} {u}" if u == "o" else f"{b:.1f} {u}".replace(".", ",")
        b /= 1024
    return f"{b:.2f} To".replace(".", ",")


def safe_name(name, max_len=150):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name or "")).strip(" .")
    return name[:max_len] or "fichier"


def platform_of(url):
    host = (urlparse(url).hostname or "").lower()
    host = re.sub(r"^(www|m|music|mobile)\.", "", host)
    known = {
        "youtube.com": "YouTube", "youtu.be": "YouTube", "vimeo.com": "Vimeo", "dailymotion.com": "Dailymotion",
        "tiktok.com": "TikTok", "instagram.com": "Instagram", "facebook.com": "Facebook", "fb.watch": "Facebook",
        "twitter.com": "X", "x.com": "X", "twitch.tv": "Twitch", "soundcloud.com": "SoundCloud",
        "reddit.com": "Reddit", "bilibili.com": "Bilibili", "ok.ru": "OK.ru", "vk.com": "VK",
        "francetv.fr": "France TV", "arte.tv": "Arte", "rumble.com": "Rumble", "bandcamp.com": "Bandcamp",
    }
    for k, v in known.items():
        if host == k or host.endswith("." + k):
            return v
    return host or "Web"


class _Logger:
    def __init__(self, item):
        self.item = item

    def _add(self, level, msg):
        msg = re.sub(r"\x1B\[[0-?]*[ -/]*[@-~]", "", str(msg))
        lines = self.item.setdefault("log", [])
        lines.append(f"[{level}] {msg}"[:600])
        del lines[:-60]

    def debug(self, msg):
        if not msg.startswith("[debug] "):
            self._add("info", msg)

    def info(self, msg):
        self._add("info", msg)

    def warning(self, msg):
        self._add("avert.", msg)

    def error(self, msg):
        self._add("erreur", msg)


class DownloadManager:
    def __init__(self):
        self.items = collections.OrderedDict()
        self.lock = threading.RLock()
        self.paused_all = False
        self._dirty = set()
        self._removed = set()
        self._wake = threading.Event()
        self._bases = {}              # id -> nom de fichier réservé (deux « Vidéo » simultanées ne se mélangent pas)
        self.cookie_provider = None   # fourni par le navigateur intégré (cookies de session)
        self.on_finished = []         # rappels (notifications…)
        self._load_history()
        threading.Thread(target=self._dispatcher, name="dl-dispatch", daemon=True).start()
        threading.Thread(target=self._publisher, name="dl-publish", daemon=True).start()

    # ── Persistance ─────────────────────────────────────────────────────
    def _load_history(self):
        for it in load_json(paths.DL_HISTORY_FILE, list):
            if it.get("phase") == "Analyse de la playlist":
                continue                  # analyse de playlist interrompue : rien à reprendre
            if it.get("status") in ACTIVE:
                it.update(status="paused", phase="Interrompu — cliquez sur Reprendre", speed="", eta="", speed_bps=0)
            self.items[it["id"]] = it

    def _save_history(self):
        with self.lock:
            data = [self._public(i) for i in self.items.values()][-HISTORY_MAX:]
        save_json(paths.DL_HISTORY_FILE, data)

    # ── Publication temps réel ──────────────────────────────────────────
    def _touch(self, item):
        with self.lock:
            self._dirty.add(item["id"])

    def _publisher(self):
        last_save = 0
        while True:
            time.sleep(0.4)
            with self.lock:
                dirty = [self._public(self.items[i]) for i in self._dirty if i in self.items]
                removed = list(self._removed)
                self._dirty.clear()
                self._removed.clear()
            if dirty or removed:
                events.publish("downloads", {"items": dirty, "removed": removed, "summary": self.summary()})
            if dirty and time.time() - last_save > 5:
                last_save = time.time()
                try:
                    self._save_history()
                except Exception:
                    log.exception("sauvegarde historique")

    @staticmethod
    def _public(it):
        return {k: v for k, v in it.items() if not k.startswith("_")}

    def snapshot(self):
        with self.lock:
            return [self._public(i) for i in self.items.values()]

    def summary(self):
        with self.lock:
            items = list(self.items.values())
        active = [i for i in items if i["status"] in ("starting", "downloading", "processing")]
        queued = [i for i in items if i["status"] in ("queued", "waiting")]
        speed = sum(i.get("speed_bps") or 0 for i in active)
        return {
            "active": len(active), "queued": len(queued),
            "done": sum(1 for i in items if i["status"] == "done"),
            "errors": sum(1 for i in items if i["status"] == "error"),
            "paused": sum(1 for i in items if i["status"] == "paused"),
            "speed_bps": speed, "speed": human_size(speed) + "/s" if speed else "",
            "paused_all": self.paused_all,
        }

    # ── Ajout ───────────────────────────────────────────────────────────
    def add(self, url, opts=None, source="app"):
        opts = dict(opts or {})
        s = settings.get()
        preset = settings.preset(opts.get("preset"))
        kind = opts.get("kind") or preset.get("kind", "video")
        container = (opts.get("container") or preset.get("container") or "mp4").lower()
        if container in AUDIO_FORMATS or container == "original" or opts.get("content") == "audio":
            kind = "audio"
        quality = str(opts.get("quality") or preset.get("quality") or "best")
        if opts.get("container") and opts["container"] != preset.get("container"):
            preset = {}                               # autre format choisi : les codecs du préréglage ne s'appliquent plus
        if kind == "image":
            container, choice = "", None
        else:
            choice = formats.clean_choice({
                "content": "audio" if kind == "audio" else ("mute" if (opts.get("content") or preset.get("content")) == "mute" else "both"),
                "quality": quality, "container": container, "abr": opts.get("abr") or (quality if kind == "audio" else preset.get("abr")),
                "lang": opts.get("lang"), "vcodec": opts.get("vcodec") or preset.get("vcodec"), "acodec": opts.get("acodec") or preset.get("acodec")})
            container = choice["container"]
            quality = quality if kind == "audio" else choice["quality"]
        item = {
            "id": uuid.uuid4().hex[:12],
            "url": url.strip(),
            "title": opts.get("title") or url.strip(),
            "thumbnail": opts.get("thumbnail", ""),
            "uploader": opts.get("uploader", ""),
            "platform": platform_of(url),
            "kind": kind,
            "container": container,
            "quality": quality,
            "choice": choice, "plan": None, "result": None, "base": "", "conv": False,
            "folder": opts.get("folder") or places.folder_for(kind, s),
            "auto_folder": not opts.get("folder"),
            "custom_name": (opts.get("custom_name") or "").strip(),
            "section": opts.get("section") or None,          # {"start": "1:20", "end": "2:45"}
            "subtitles": opts.get("subtitles", s["subtitles"]),
            "sponsorblock": opts.get("sponsorblock", s["sponsorblock"]),
            "split_chapters": opts.get("split_chapters", s["split_chapters"]),
            "group": opts.get("group", ""),
            "group_id": opts.get("group_id", ""),
            "playlist_index": opts.get("playlist_index"),
            "source": source,
            "status": "queued",
            "phase": "En attente",
            "progress": 0.0,
            "downloaded": 0, "total": 0, "speed_bps": 0, "eta_s": None,
            "size_str": "", "speed": "", "eta": "",
            "filepaths": [], "error": "", "warning": "", "log": [],
            "created": time.time(), "started": None, "finished": None,
            "start_at": opts.get("start_at") or None,
            "duration": opts.get("duration") or 0,
            "_cookies_file": opts.get("cookies_file") or "",
        }
        if item["start_at"]:
            item["status"] = "waiting"
            item["phase"] = "Programmé"
        if opts.get("_placeholder"):
            item["status"] = "processing"
            item["phase"] = "Analyse de la playlist"
            item["_placeholder"] = True
        if opts.get("folder"):
            settings.add_recent(item["folder"])
        with self.lock:
            self.items[item["id"]] = item
        self._touch(item)
        self._wake.set()
        return self._public(item)

    def add_many(self, urls, opts=None, source="app"):
        added = []
        for u in urls:
            if is_playlist_url(u) and (opts or {}).get("expand_playlists", True):
                added.append(self.add_playlist(u, opts, source))
            else:
                added.append(self.add(u, opts, source))
        return added

    def add_playlist(self, url, opts=None, source="app"):
        """Développe une playlist/chaîne en éléments individuels (en arrière-plan)."""
        placeholder = self.add(url, dict(opts or {}, title="Lecture de la playlist…", _placeholder=True), source)
        with self.lock:
            ph = self.items[placeholder["id"]]

        def run():
            try:
                entries, title = flat_entries(url, opts)
                if not entries:
                    raise RuntimeError("Aucune vidéo trouvée dans cette playlist.")
                gid = uuid.uuid4().hex[:8]
                sel = (opts or {}).get("indices")
                for n, e in enumerate(entries, 1):
                    if sel and n not in sel:
                        continue
                    o = dict(opts or {}, title=e["title"], thumbnail=e.get("thumbnail", ""), uploader=e.get("uploader", ""),
                             group=title, group_id=gid, playlist_index=n, duration=e.get("duration") or 0)
                    self.add(e["url"], o, source)
                self.remove(placeholder["id"])
                events.toast(f"Playlist « {title} » : {len(sel) if sel else len(entries)} vidéo(s) ajoutée(s)", "success")
            except Exception as ex:
                with self.lock:
                    ph["status"] = "error"
                    ph["error"] = clean_error(ex)
                    ph["phase"] = "Erreur"
                self._touch(ph)
        threading.Thread(target=run, daemon=True).start()
        return placeholder

    # ── Contrôle ────────────────────────────────────────────────────────
    def get(self, item_id):
        with self.lock:
            it = self.items.get(item_id)
            return self._public(it) if it else None

    def pause(self, item_id):
        with self.lock:
            it = self.items.get(item_id)
            if not it:
                return
            if it["status"] in ("queued", "waiting"):
                it["status"] = "paused"
                it["phase"] = "En pause"
            elif it["status"] in ("starting", "downloading"):
                it["_pause"], it["_resume"] = True, False
        self._touch(it)

    def resume(self, item_id):
        with self.lock:
            it = self.items.get(item_id)
            if it and it["status"] in ("paused", "error", "cancelled"):
                it.update(status="queued", phase="En attente", error="", warning="", conv=False, _pause=False, _cancel=False)
            elif it and it.get("_pause"):
                it["_resume"] = True          # la pause demandée n'a pas encore pris effet : il repartira aussitôt après
        if it:
            self._touch(it)
            self._wake.set()

    retry = resume

    def cancel(self, item_id):
        with self.lock:
            it = self.items.get(item_id)
            if not it:
                return
            if it["status"] in ("queued", "waiting", "paused"):
                it.update(status="cancelled", phase="Annulé", finished=time.time())
                self._cleanup_parts(it)
            elif it["status"] in ACTIVE:
                it["_cancel"] = True
        self._touch(it)

    def remove(self, item_id, delete_file=False):
        with self.lock:
            it = self.items.get(item_id)
            if not it:
                return
            if it["status"] in ("starting", "downloading", "processing") and not it.get("_placeholder"):
                it["_cancel"] = True
                it["_remove"] = True
                return
            self.items.pop(item_id, None)
            self._removed.add(item_id)
        if delete_file:
            for f in it.get("filepaths", []):
                recycle(f)

    def move_top(self, item_id):
        with self.lock:
            if item_id in self.items:
                self.items.move_to_end(item_id, last=False)
                self._touch(self.items[item_id])
        self._wake.set()

    def pause_all(self):
        self.paused_all = True
        with self.lock:
            ids = [i for i, it in self.items.items() if it["status"] in ACTIVE]
        for i in ids:
            self.pause(i)
        events.publish("downloads", {"items": [], "removed": [], "summary": self.summary()})

    def resume_all(self):
        self.paused_all = False
        with self.lock:
            ids = [i for i, it in self.items.items() if it["status"] == "paused" or it.get("_pause")]
        for i in ids:
            self.resume(i)
        events.publish("downloads", {"items": [], "removed": [], "summary": self.summary()})

    def clear(self, which="finished"):
        with self.lock:
            if which == "all":
                targets = [i for i, it in self.items.items() if it["status"] not in ("starting", "downloading", "processing")]
            elif which == "errors":
                targets = [i for i, it in self.items.items() if it["status"] in ("error", "cancelled")]
            else:
                targets = [i for i, it in self.items.items() if it["status"] in FINISHED]
            for i in targets:
                self.items.pop(i, None)
                self._removed.add(i)
        self._save_history()
        return len(targets)

    def has_active(self):
        with self.lock:
            return any(it["status"] in ACTIVE for it in self.items.values())

    # ── Ordonnanceur ────────────────────────────────────────────────────
    def _dispatcher(self):
        while True:
            self._wake.wait(timeout=1.0)
            self._wake.clear()
            now = time.time()
            with self.lock:
                for it in self.items.values():
                    if it["status"] == "waiting" and (it.get("start_at") or 0) <= now:
                        it["status"] = "queued"
                        it["phase"] = "En attente"
                        self._touch(it)
                if self.paused_all:
                    continue
                running = [i for i in self.items.values() if i["status"] in ("starting", "downloading", "processing")
                           and not i.get("_placeholder")]
                slots = max(1, int(settings.get().get("max_concurrent", 3))) - len(running)
                to_start = []
                for it in self.items.values():
                    if slots <= 0:
                        break
                    if it["status"] == "queued":
                        it["status"] = "starting"
                        it["phase"] = "Démarrage"
                        to_start.append(it)
                        slots -= 1
            for it in to_start:
                self._touch(it)
                threading.Thread(target=self._run, args=(it,), name="dl-" + it["id"], daemon=True).start()

    def _run(self, it):
        it["started"] = it.get("started") or time.time()
        it["error"] = ""
        try:
            if it["kind"] == "image":
                self._download_image(it)
            else:
                self._download_media(it)
            with self.lock:
                it.update(status="done", progress=100.0, phase="Terminé", finished=time.time(), speed="", eta="", speed_bps=0)
            self._touch(it)
            for cb in list(self.on_finished):
                try:
                    cb(self._public(it))
                except Exception:
                    log.exception("rappel fin")
        except Exception as ex:
            if it.get("_cancel") or it.get("_pause"):
                with self.lock:
                    if it.get("_pause") and not it.get("_cancel"):
                        it.update(status="paused", phase="En pause", speed="", eta="", speed_bps=0, conv=False, _pause=False)
                    else:
                        it.update(status="cancelled", phase="Annulé", finished=time.time(), speed="", eta="", speed_bps=0, conv=False)
                        if not settings.get().get("keep_partial_on_cancel"):
                            self._cleanup_parts(it)
            else:
                log.warning("échec %s : %s", it["url"], ex)
                with self.lock:
                    it.update(status="error", phase="Erreur", error=clean_error(ex), finished=time.time(), speed="", eta="", speed_bps=0, conv=False)
            self._touch(it)
        finally:
            it["_info"] = None
            with self.lock:
                self._bases.pop(it["id"], None)
                again = it.pop("_resume", False) and it["status"] == "paused"
            if it.pop("_remove", False):
                with self.lock:
                    self.items.pop(it["id"], None)
                    self._removed.add(it["id"])
            elif again:
                self.resume(it["id"])
            self._wake.set()

    # ── Téléchargement d'image directe ──────────────────────────────────
    def _download_image(self, it):
        s = settings.get()
        places.prepare(it["folder"])
        proxies = proxy_dict(s)
        r = requests.get(it["url"], headers={"User-Agent": s.get("user_agent") or UA}, stream=True, timeout=60,
                         proxies=proxies)
        r.raise_for_status()
        total = int(r.headers.get("content-length") or 0)
        ctype = (r.headers.get("content-type") or "").split(";")[0]
        ext = os.path.splitext(urlparse(it["url"]).path)[1].lstrip(".").lower()[:5]
        if not ext or len(ext) > 4:
            ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}.get(ctype, "jpg")
        base = safe_name(it["custom_name"] or it["title"] or "image")
        path = unique_path(os.path.join(it["folder"], f"{base}.{ext}"))
        it["status"] = "downloading"
        it["phase"] = "Image"
        done = 0
        t0 = time.time()
        with open(path, "wb") as f:
            for chunk in r.iter_content(65536):
                if it.get("_cancel") or it.get("_pause"):
                    raise _stop()
                f.write(chunk)
                done += len(chunk)
                el = max(time.time() - t0, 0.001)
                self._set_progress(it, done, total, done / el, None)
        it["filepaths"] = [path]

    # ── Téléchargement yt-dlp ───────────────────────────────────────────
    def _download_media(self, it):
        """Plusieurs tentatives, de la plus normale à la plus prudente, puis mise à jour du moteur si le site a changé."""
        variants = [{}]
        if settings.get().get("cookies_source", "builtin") != "none":
            variants.append({"cookies": False})
        if "youtu" in it["url"]:
            variants.append({"cookies": False, "clients": "android_vr,web_safari,tv"})
        last = None
        it["_info"] = None
        it["_avoid"] = set()                          # pistes refusées par le site : on prend leur jumelle
        for healed in (False, True):
            for n, v in enumerate(variants):
                for _ in range(5):
                    it["_tracks"], it["_got"] = [], 0
                    try:
                        return self._attempt(it, v)
                    except Exception as ex:
                        if it.get("_cancel") or it.get("_pause") or isinstance(ex, (places.PlaceError, PlanError)) or _definitive(ex):
                            raise
                        last = ex
                        log.info("tentative (%d) pour %s, pistes %s : %s", n + 1, it["url"], it["_tracks"], str(ex)[:200])
                        it.update(status="starting", phase="Nouvelle tentative, autrement…", speed="", eta="")
                        self._touch(it)
                        if not it["_tracks"]:
                            break                     # échec à la lecture de la page : changer de méthode
                        it["_avoid"].add(it["_tracks"][min(it["_got"], len(it["_tracks"]) - 1)])
            if healed or not self._heal(it):
                break
            it["_avoid"].clear()
            it["_info"] = None
        raise last

    def _heal(self, it):
        """Le site a peut-être changé : on prend le dernier moteur, sans déranger les autres téléchargements."""
        if not settings.get().get("engine_auto", True) or not (engine.pending or engine.due(1)):
            return False
        it["phase"] = "Mise à jour du moteur…"
        self._touch(it)
        try:
            if not engine.pending and not engine.update()["updated"]:
                return False
            with self.lock:
                if any(i["status"] in ("starting", "downloading", "processing") and i is not it for i in self.items.values()):
                    return False                      # sera chargé dès que la file est vide
                engine.reload()
            return True
        except Exception as e:
            log.warning("mise à jour du moteur : %s", e)
            return False

    def probe(self, url):
        """Lecture des pistes d'un lien, avec les mêmes comptes et les mêmes tentatives qu'un vrai téléchargement."""
        it = {"url": url, "kind": "video", "folder": "", "custom_name": "", "container": ""}
        last = None
        for v in [{}, {"cookies": False}] + ([{"cookies": False, "clients": "android_vr,web_safari,tv"}] if "youtu" in url else []):
            try:
                with engine.mod.YoutubeDL(self.build_ydl_opts(it, variant=v)) as ydl:
                    return ydl.extract_info(url, download=False)
            except Exception as ex:
                last = ex
                if _definitive(ex):
                    break
        raise last

    def _attempt(self, it, variant):
        key = repr(variant)
        if (it.get("_info") or [None])[0] != key:     # la page n'est relue que si la méthode change
            with engine.mod.YoutubeDL(self.build_ydl_opts(it, variant=variant)) as probe:
                it["_info"] = (key, probe.extract_info(it["url"], download=False), probe.cookiejar)
        _, info, jar = it["_info"]
        if info and info.get("_type") == "playlist":
            entries = [e for e in info.get("entries") or [] if e]
            if not entries:
                raise RuntimeError("Aucune vidéo trouvée sur cette page.")
            info = entries[0]                         # publication à plusieurs médias : le premier
        if not info:
            raise RuntimeError("Aucune information récupérée.")
        tools.read_codecs(info, proxy_url(settings.get(), it["url"]))
        if it["_avoid"]:
            left = [f for f in info.get("formats") or [] if f.get("format_id") not in it["_avoid"]]
            if left:
                info = dict(info, formats=left)
        p = formats.plan(info, it["choice"], section_fraction(it.get("section"), info.get("duration")))
        if not p["ok"]:
            raise PlanError(p["error"])
        if p["content"] == "audio" and it["kind"] != "audio":
            it["kind"] = "audio"
            if it.get("auto_folder"):
                it["folder"] = places.folder_for("audio", settings.get())
        it["plan"] = p
        it["container"] = p["container"]
        it["warning"] = " ".join(p["warnings"])
        places.prepare(it["folder"], p["size"] * (2 if p["v_action"] == "convert" else 1))
        opts = self.build_ydl_opts(it, p, variant)
        state = {"phase_idx": 0, "files": [], "base_done": 0, "last_file": None, "phase_total": 0}

        def progress_hook(d):
            if it.get("_cancel") or it.get("_pause"):
                raise _stop()
            info = d.get("info_dict") or {}
            if it["title"] == it["url"] and info.get("title"):
                it["title"] = info["title"]
            if not it["thumbnail"] and info.get("thumbnail"):
                it["thumbnail"] = info["thumbnail"]
            if not it["uploader"]:
                it["uploader"] = info.get("uploader") or info.get("channel") or ""
            if not it.get("duration") and info.get("duration"):
                it["duration"] = info["duration"]
            fn = d.get("filename")
            if fn and fn != state["last_file"]:
                if state["last_file"] is not None:
                    state["base_done"] += state["phase_total"]
                    state["phase_idx"] += 1
                state["last_file"] = fn
                state["files"].append(fn)
                it.setdefault("_parts", []).append(fn)
            vc = info.get("vcodec")
            label = "Audio" if (vc in (None, "none") and info.get("acodec") not in (None, "none")) else "Vidéo"
            if it["kind"] == "audio":
                label = "Audio"
            n_req = it.get("_n_tracks") or 1
            if d["status"] == "downloading":
                done = d.get("downloaded_bytes") or 0
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                state["phase_total"] = total
                grand_total = it.get("_grand_total") or 0
                overall_done = state["base_done"] + done
                overall_total = max(grand_total, state["base_done"] + total)
                it["status"] = "downloading"
                it["phase"] = label + (f" ({state['phase_idx'] + 1}/{max(n_req, state['phase_idx'] + 1)})" if n_req > 1 else "")
                if d.get("fragment_count"):
                    it["phase"] += f" · fragment {d.get('fragment_index', 0)}/{d['fragment_count']}"
                self._set_progress(it, overall_done, overall_total, d.get("speed"), d.get("eta"))
            elif d["status"] == "finished":
                it["_got"] = it.get("_got", 0) + 1
                state["phase_total"] = d.get("total_bytes") or d.get("downloaded_bytes") or state["phase_total"]

        def pp_hook(d):
            if it.get("_cancel"):
                raise _stop()
            names = {
                "Merger": "Assemblage vidéo + audio", "FFmpegMerger": "Assemblage vidéo + audio",
                "ExtractAudio": "Extraction audio", "FFmpegExtractAudio": "Extraction audio",
                "VideoRemuxer": "Mise en conteneur", "FFmpegVideoRemuxer": "Mise en conteneur",
                "VideoConvertor": "Conversion vidéo", "FFmpegVideoConvertor": "Conversion vidéo",
                "EmbedThumbnail": "Ajout de la pochette", "Metadata": "Écriture des métadonnées",
                "FFmpegMetadata": "Écriture des métadonnées", "EmbedSubtitle": "Incrustation des sous-titres",
                "SponsorBlock": "SponsorBlock", "ModifyChapters": "Suppression des segments",
                "SplitChapters": "Découpage par chapitres", "FFmpegSplitChapters": "Découpage par chapitres",
            }
            if d.get("status") == "started":
                pp = d.get("postprocessor", "")
                if "Thumbnail" in pp and not state["files"]:
                    it["phase"] = "Préparation de la miniature…"   # avant le téléchargement
                    self._touch(it)
                    return
                it["status"] = "processing"
                it["phase"] = names.get(pp, "Finalisation") + "…"
                it["speed"] = ""
                it["eta"] = ""
                self._touch(it)
            elif d.get("status") == "finished":
                fp = (d.get("info_dict") or {}).get("filepath")
                if fp:
                    it["_final"] = fp

        opts["progress_hooks"] = [progress_hook]
        opts["postprocessor_hooks"] = [pp_hook]
        opts["logger"] = _Logger(it)

        if it["title"] in (it["url"], "Lecture de la playlist…") and info.get("title"):
            it["title"] = info["title"]
        it["thumbnail"] = it["thumbnail"] or info.get("thumbnail") or ""
        it["uploader"] = it["uploader"] or info.get("uploader") or info.get("channel") or ""
        it["duration"] = it.get("duration") or info.get("duration") or 0
        it["_grand_total"] = p["size"] if "convert" not in (p["v_action"], p["a_action"]) else 0
        it["_tracks"] = p["format"].split("+")
        it["_n_tracks"] = len(it["_tracks"])
        self._touch(it)
        with engine.mod.YoutubeDL(opts) as ydl:
            ydl.cookiejar = jar                       # certains sites (TikTok, Facebook) exigent les cookies reçus à l'analyse
            existing = self._reserve(ydl, info, it, p)
            if existing:
                it.update(filepaths=[existing], warning="Déjà présent : fichier conservé.", size_str=human_size(os.path.getsize(existing)))
                return
            # Sans ce nettoyage, les pistes choisies à la lecture se mélangent à la demande (refus 400/403 en « son seul »).
            info = ydl.process_ie_result(ydl.sanitize_info(info, remove_private_keys=True), download=True)

        files = []
        for rd in (info or {}).get("requested_downloads") or []:
            fp = rd.get("filepath") or rd.get("_filename")
            if fp:
                files.append(fp)
        if it.get("_final"):
            files = [it["_final"]] + [f for f in files if f != it["_final"]]
        files = [f for f in dict.fromkeys(files) if f and os.path.isfile(f)]
        if it.get("split_chapters"):
            files += [c["filepath"] for c in (info or {}).get("chapters") or [] if c.get("filepath") and os.path.isfile(c["filepath"])]
        if not files:
            if settings.get().get("use_archive"):
                it["warning"] = "Déjà téléchargé (archive) — ignoré."
                return
            raise RuntimeError("Le site n'a envoyé aucun fichier.")

        # Contrôle : le fichier reçu est mesuré, puis corrigé s'il n'est pas conforme à ce qui était annoncé.
        def on_phase(txt):
            it.update(status="processing", phase=txt + "…", speed="", eta="", conv=False)
            self._touch(it)

        def on_pct(v):
            it.update(progress=round(v, 1), conv=True)
            self._touch(it)
        on_phase("Contrôle du fichier")
        files[0], res = transcode.finalize(files[0], p, on_phase, on_pct, lambda: it.get("_cancel") or it.get("_pause"))
        it["conv"] = False
        it["result"] = dict(res, planned=p["size"], compat=formats.compat(res["container"], res["vcodec"], res["acodec"]))
        if p["content"] == "both" and p["acodec"] != "none" and res["acodec"] == "none" and res["vcodec"] != "none":
            it["warning"] = "Attention : ce fichier n'a pas de son (la source n'en a pas envoyé)."
        it["filepaths"] = files
        self._cleanup_parts(it)
        size = sum(os.path.getsize(f) for f in files)
        it.update(downloaded=size, total=size, size_str=human_size(size))

    def _reserve(self, ydl, info, it, p):
        """Choisit un nom libre et le réserve. Renvoie le fichier déjà présent si le réglage demande de le garder."""
        ext = p["container"]
        if ext in ("alac", "aac") and it["kind"] == "audio":
            ext = "m4a"
        base = os.path.splitext(ydl.prepare_filename(dict(info, ext="mp4")))[0]
        folder, name = os.path.split(base)
        if name.strip().lower() in ("vidéo", "video", "facebook", "facebook video", "reel", "instagram", "tiktok", "na"):
            name = " - ".join(x for x in (it["platform"], it["uploader"], str(info.get("id") or "")) if x)
        name = safe_name(re.sub(r"\s{2,}", " ", name), 400)
        while len(name.encode("utf-8")) > 180 or (os.name == "nt" and len(name) > 60 and len(folder) + len(name) > 225):
            name = name[:-1]
        base = os.path.join(folder, name.rstrip(" ."))
        exts = {ext} if it["kind"] == "audio" else {ext, "mkv", "mp4"}
        with self.lock:
            taken = {v.lower() for k, v in self._bases.items() if k != it["id"]}
            if settings.get().get("skip_existing") and os.path.isfile(f"{base}.{ext}"):
                return f"{base}.{ext}"
            cand, n = it.get("base") or base, 1       # une reprise retrouve son fichier partiel
            if os.path.dirname(cand) != folder:
                cand = base
            while cand.lower() in taken or any(os.path.exists(f"{cand}.{e}") for e in exts):
                n += 1
                cand = f"{base} ({n})"
            self._bases[it["id"]] = it["base"] = cand
        ydl.params["outtmpl"]["default"] = cand.replace("%", "%%") + ".%(ext)s"
        return None

    def _set_progress(self, it, done, total, speed, eta):
        it["downloaded"] = done
        it["total"] = total or 0
        if total:
            it["progress"] = round(min(99.9, done * 100.0 / total), 1)
        it["speed_bps"] = speed or 0
        it["speed"] = (human_size(speed) + "/s") if speed else ""
        if eta is None and speed and total:
            eta = (total - done) / speed if speed else None
        it["eta_s"] = eta
        it["eta"] = fmt_eta(eta)
        it["size_str"] = (human_size(done) or "0 o") + (" / " + human_size(total) if total else "")
        self._touch(it)

    def _cleanup_parts(self, it):
        folder = it.get("folder") or ""
        for fp in it.get("_parts", []):
            for f in glob.glob(glob.escape(fp) + "*"):
                if f.endswith((".part", ".ytdl")) or ".part-Frag" in f:
                    try:
                        os.remove(f)
                    except OSError:
                        pass

    # ── Construction des options yt-dlp ─────────────────────────────────
    def build_ydl_opts(self, it, p=None, variant=None):
        """Sans plan : simple lecture des pistes. Avec plan : téléchargement complet."""
        s = settings.get()
        variant = variant or {}
        args = ["--no-colors", "--windows-filenames", "--no-mtime", "--continue",
                "--retries", str(s.get("retries", 10)), "--fragment-retries", str(s.get("retries", 10)),
                "-N", str(max(1, int(s.get("fragments", 4))))]
        args += ["--no-overwrites"]   # jamais d'écrasement ; homonymes gérés par _reserve
        folder = it["folder"]
        sub = ""
        org = s.get("organize", "none")
        if org == "platform":
            sub = "%(extractor_key)s"
        elif org == "channel":
            sub = "%(uploader,channel|Divers)s"
        elif org == "date":
            sub = time.strftime("%Y-%m")
        if it.get("group") and (s.get("playlist_subfolder") or org == "playlist"):
            sub = os.path.join(sub, safe_name(it["group"], 80).replace("%", "%%")) if sub else safe_name(it["group"], 80).replace("%", "%%")
        name = safe_name(it["custom_name"]).replace("%", "%%") if it["custom_name"] else (s.get("filename_template") or "%(title)s")
        if it.get("playlist_index") and not it["custom_name"]:
            name = f"{int(it['playlist_index']):03d} - {name}"
        if it.get("section"):
            name += " [extrait]"
        out = os.path.join(sub, name + ".%(ext)s") if sub else name + ".%(ext)s"
        args += ["-P", folder, "-o", out]
        if it.get("split_chapters"):
            args += ["--split-chapters", "-o", "chapter:" + os.path.join(sub or "", safe_name(it["title"], 60).replace("%", "%%"),
                                                                         "%(section_number)02d - %(section_title)s.%(ext)s")]

        container = it["container"] or "mp4"
        converting = check = False
        if p is None:
            args += ["-f", "bv*+ba/b/bv*/ba"]
        elif p["content"] == "audio":
            args += ["-f", p["format"], "-x", "--audio-format", "best" if p.get("original") else {"ogg": "vorbis"}.get(container, container)]
            if p["a_action"] != "copy" and p["acodec"] in ("mp3", "aac", "opus", "vorbis"):
                args += ["--audio-quality", f"{p['a_kbps']}K"]
        else:
            args += ["-f", p["format"]]
            converting = "convert" in (p["v_action"], p["a_action"]) or p["content"] == "mute"
            check = "check" in (p["v_action"], p["a_action"])
            if converting:
                args += ["--merge-output-format", "mkv"]
            elif not check:
                args += ["--merge-output-format", container, "--remux-video", container]

        sec = it.get("section")
        if sec and (sec.get("start") or sec.get("end")):
            args += ["--download-sections", f"*{sec.get('start') or '0'}-{sec.get('end') or 'inf'}", "--force-keyframes-at-cuts"]
            if p and p["content"] != "audio" and p["container"] != "webm":
                # Sans cela, FFmpeg réencode les pistes VP9 en VP9 : des heures pour de la 4K. Le conteneur intermédiaire accepte tout.
                args += ["--downloader-args", "ffmpeg_o:-c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -f matroska"]

        embed_ok_thumb = p is not None and not converting and not check and \
            container in ("mp3", "m4a", "mp4", "mov", "opus", "flac", "ogg") + (("mkv",) if tools.ffprobe_path() else ())
        if s.get("embed_metadata", True):
            args += ["--embed-metadata"]
            if s.get("embed_chapters", True) and container in ("mp4", "mkv", "mov", "m4a", "webm"):
                args += ["--embed-chapters"]
        if s.get("embed_thumbnail", True) and embed_ok_thumb:
            args += ["--embed-thumbnail", "--convert-thumbnails", "jpg"]
        if it.get("subtitles"):
            args += ["--write-subs", "--sub-langs", s.get("subtitle_langs") or "fr,en"]
            if s.get("auto_subtitles", True):
                args += ["--write-auto-subs"]
            if s.get("embed_subtitles", True) and container in ("mp4", "mkv", "webm", "mov"):
                args += ["--embed-subs"]
            else:
                args += ["--convert-subs", "srt"]
        if it.get("sponsorblock") and it["kind"] != "image":
            cats = ",".join(s.get("sponsorblock_categories") or ["sponsor"])
            args += ["--sponsorblock-remove", cats]
        if s.get("rate_limit_kb"):
            args += ["--limit-rate", f"{int(s['rate_limit_kb'])}K"]
        if s.get("use_archive"):
            args += ["--download-archive", paths.ARCHIVE_FILE]
        if s.get("user_agent"):
            args += ["--add-headers", "User-Agent:" + s["user_agent"]]

        proxy = proxy_url(s, it["url"])
        if proxy:
            args += ["--proxy", proxy]

        ff = tools.ffmpeg_dir()
        if ff:
            args += ["--ffmpeg-location", ff]
        args += ["--no-playlist"]

        parsed = engine.mod.parse_options(args)
        opts = parsed.ydl_opts
        opts.update({"quiet": True, "no_warnings": False, "noprogress": True, "ignoreerrors": False})   # la vraie erreur doit remonter
        if variant.get("clients"):
            opts.setdefault("extractor_args", {})["youtube"] = {"player_client": variant["clients"].split(",")}
        if p is None:
            opts["logger"] = _Logger(it)
        rt = tools.js_runtimes()
        if rt:
            opts["js_runtimes"] = rt

        # Cookies : session du navigateur intégré, navigateur installé, ou fichier
        src = s.get("cookies_source", "builtin") if variant.get("cookies", True) else "none"
        cookie_file = it.get("_cookies_file") if src != "none" else None
        if not cookie_file and src == "builtin" and self.cookie_provider:
            try:
                cookie_file = self.cookie_provider(it["url"])
            except Exception:
                cookie_file = None
        if cookie_file and os.path.isfile(cookie_file):
            opts["cookiefile"] = cookie_file
        elif src in ("chrome", "firefox", "edge", "brave", "opera", "vivaldi"):
            opts["cookiesfrombrowser"] = (src,)
        elif src == "file" and s.get("cookies_file") and os.path.isfile(s["cookies_file"]):
            opts["cookiefile"] = s["cookies_file"]
        return opts


# ── Utilitaires ─────────────────────────────────────────────────────────
def fmt_eta(eta):
    if eta is None:
        return ""
    try:
        eta = int(eta)
    except (TypeError, ValueError):
        return ""
    h, r = divmod(eta, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def clean_error(ex):
    msg = re.sub(r"\x1B\[[0-?]*[ -/]*[@-~]", "", str(ex)).replace("ERROR: ", "").strip()
    low = msg.lower()
    hints = [
        ("sign in to confirm", "YouTube demande une connexion : connectez-vous à YouTube dans le Navigateur intégré (onglet « En ligne »), puis réessayez."),
        ("private video", "Vidéo privée : connectez-vous au compte qui y a accès dans le Navigateur intégré."),
        ("login required", "Connexion requise : identifiez-vous sur ce site dans le Navigateur intégré, puis réessayez."),
        ("confirm your age", "Contenu soumis à l'âge : connectez-vous dans le Navigateur intégré."),
        ("age-restricted", "Contenu soumis à l'âge : connectez-vous dans le Navigateur intégré."),
        ("unsupported url", "Ce lien n'est pas pris en charge (ouvrez la page dans le Navigateur intégré et utilisez le bouton de capture)."),
        ("http error 403", "Accès refusé (403). Réessayez, ou mettez à jour le moteur (Paramètres › Moteurs)."),
        ("ffmpeg not found", "FFmpeg est requis pour cette opération (Paramètres › Moteurs)."),
        ("requested format is not available", "Ce format/qualité n'existe pas pour cette vidéo : choisissez « Meilleure »."),
        ("unable to connect", "Connexion impossible : vérifiez Internet, le proxy ou Tor."),
        ("video unavailable", "Cette vidéo n'existe plus ou a été retirée."),
        ("not available in your country", "Cette vidéo est bloquée dans votre pays."),
        ("page needs to be reloaded", "YouTube a refusé la lecture. Réessayez dans quelques minutes ; si cela persiste, connectez-vous à YouTube dans le Navigateur intégré."),
        ("no space left", "Le disque de destination est plein."),
        ("getaddrinfo", "Pas de connexion Internet."),
        ("cannot parse data", "Ce site a changé ou exige une connexion : ouvrez la vidéo dans le Navigateur intégré, connectez-vous, puis réessayez."),
    ]
    for key, hint in hints:
        if key in low:
            return f"{hint}\n\nDétail : {msg[:400]}"
    return msg[:700]


class PlanError(RuntimeError):
    pass


def _definitive(ex):
    low = str(ex).lower()
    return any(k in low for k in ("unsupported url", "private video", "video unavailable", "has been removed", "not available in your country", "no space left",
                                  "getaddrinfo", "failed to resolve", "is not a valid url", "http error 404", "conversion impossible"))


def _secs(v):
    try:
        t = 0.0
        for x in str(v).strip().split(":"):
            t = t * 60 + float(x or 0)
        return t
    except ValueError:
        return 0.0


def section_fraction(sec, duration):
    if not sec or not duration:
        return 1.0
    start, end = _secs(sec.get("start") or 0), _secs(sec.get("end")) if sec.get("end") else duration
    return max(0.001, min(1.0, (min(end, duration) - start) / duration))


def unique_path(path):
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{base} ({n}){ext}"):
        n += 1
    return f"{base} ({n}){ext}"


def proxy_url(s, url=""):
    if s.get("use_tor") or ".onion" in (url or ""):
        return f"socks5h://127.0.0.1:{int(s.get('tor_port') or 9150)}"
    return s.get("proxy") or ""


def proxy_dict(s, url=""):
    p = proxy_url(s, url)
    return {"http": p, "https": p} if p else None


def is_playlist_url(url):
    u = url.lower()
    if re.search(r"[?&]list=(?!rd)", u) and "watch?v=" not in u:
        return True
    return bool(re.search(r"youtube\.com/(playlist\?|@[^/]+/(videos|shorts|streams)?$|channel/|c/)", u))


def flat_entries(url, opts=None, limit=None):
    s = settings.get()
    o = {"quiet": True, "no_warnings": True, "skip_download": True, "extract_flat": "in_playlist", "noplaylist": False}
    if limit:
        o["playlistend"] = limit
    p = proxy_url(s, url)
    if p:
        o["proxy"] = p
    rt = tools.js_runtimes()
    if rt:
        o["js_runtimes"] = rt
    with engine.mod.YoutubeDL(o) as ydl:
        info = ydl.extract_info(url, download=False)
    entries = []
    for e in (info or {}).get("entries") or []:
        if not e:
            continue
        eurl = e.get("webpage_url") or e.get("url") or ""
        if e.get("ie_key") == "Youtube" or ("youtube" in url and e.get("id") and not eurl.startswith("http")):
            eurl = f"https://www.youtube.com/watch?v={e['id']}"
        thumbs = e.get("thumbnails") or []
        entries.append({
            "id": e.get("id"), "url": eurl, "title": e.get("title") or eurl,
            "duration": e.get("duration") or 0, "uploader": e.get("uploader") or e.get("channel") or "",
            "thumbnail": e.get("thumbnail") or (thumbs[-1]["url"] if thumbs else ""),
            "view_count": e.get("view_count"),
        })
    return entries, (info or {}).get("title") or "Playlist"


def recycle(path):
    """Envoie un fichier à la Corbeille Windows (récupérable) plutôt que de le supprimer."""
    if not path or not os.path.exists(path):
        return False
    if sys.platform.startswith("linux") and shutil.which("gio"):
        return subprocess.run(["gio", "trash", path], capture_output=True).returncode == 0
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class SHFILEOPSTRUCTW(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                        ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
                        ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]
        op = SHFILEOPSTRUCTW()
        op.wFunc = 3  # FO_DELETE
        op.pFrom = os.path.abspath(path) + "\0\0"
        op.fFlags = 0x0040 | 0x0010 | 0x0400 | 0x0004  # ALLOWUNDO | NOCONFIRMATION | NOERRORUI | SILENT
        return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0
    try:
        os.remove(path)
        return True
    except OSError:
        return False


manager = None


def get_manager():
    global manager
    if manager is None:
        manager = DownloadManager()
    return manager
