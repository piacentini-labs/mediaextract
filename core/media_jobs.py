"""
Conversions et compressions FFmpeg avec progression réelle, annulation et historique.

La progression est lue en direct sur la sortie « -progress pipe:1 » de FFmpeg
(temps traité / durée du fichier) → pourcentage, vitesse (×) et temps restant.
"""
import collections
import logging
import os
import subprocess
import threading
import time
import uuid

from . import events, paths, places, settings, tools
from .downloads import human_size, fmt_eta, recycle, unique_path
from .store import load_json, save_json

log = logging.getLogger("jobs")

AUDIO = {
    "mp3": ["-vn", "-c:a", "libmp3lame", "-q:a", "0"],
    "m4a": ["-vn", "-c:a", "aac", "-b:a", "256k"],
    "aac": ["-vn", "-c:a", "aac", "-b:a", "256k"],
    "wav": ["-vn", "-c:a", "pcm_s16le"],
    "flac": ["-vn", "-c:a", "flac"],
    "ogg": ["-vn", "-c:a", "libvorbis", "-q:a", "6"],
    "opus": ["-vn", "-c:a", "libopus", "-b:a", "160k"],
    "aiff": ["-vn", "-c:a", "pcm_s16be"],
}
VIDEO = {
    "mp4": ["-c:v", "{h264}", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"],
    "mkv": ["-c:v", "{h264}", "-c:a", "aac", "-b:a", "192k"],
    "mov": ["-c:v", "{h264}", "-c:a", "aac", "-b:a", "192k"],
    "avi": ["-c:v", "libx264", "-crf", "20", "-c:a", "libmp3lame", "-b:a", "192k"],
    "webm": ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-row-mt", "1", "-c:a", "libopus", "-b:a", "128k"],
    "flv": ["-c:v", "libx264", "-crf", "23", "-c:a", "aac"],
    "wmv": ["-c:v", "wmv2", "-q:v", "3", "-c:a", "wmav2"],
    "3gp": ["-c:v", "libx264", "-crf", "28", "-vf", "scale=-2:360", "-c:a", "aac", "-b:a", "96k"],
}

COMPRESS_PRESETS = {
    # qualité → CRF x264 (plus haut = plus petit)
    "max": 34, "small": 30, "balanced": 26, "high": 22, "visually_lossless": 18,
}


class JobManager:
    def __init__(self):
        self.jobs = collections.OrderedDict()
        self.lock = threading.RLock()
        self._sem = threading.Semaphore(2)
        for j in load_json(paths.JOBS_FILE, list):
            if j.get("status") in ("queued", "running"):
                j["status"] = "error"
                j["error"] = "Interrompu par la fermeture de MediaExtract."
            self.jobs[j["id"]] = j

    # ── Historique ──────────────────────────────────────────────────────
    def _save(self):
        with self.lock:
            data = [self._public(j) for j in self.jobs.values()][-400:]
        save_json(paths.JOBS_FILE, data)

    @staticmethod
    def _public(j):
        return {k: v for k, v in j.items() if not k.startswith("_")}

    def list(self, kind=None):
        with self.lock:
            return [self._public(j) for j in reversed(self.jobs.values()) if not kind or j["kind"] == kind]

    def delete(self, job_id, delete_output=False):
        with self.lock:
            j = self.jobs.get(job_id)
            if not j:
                return False
            if j["status"] in ("queued", "running"):
                self.cancel(job_id)
            self.jobs.pop(job_id, None)
        if delete_output and j.get("output"):
            recycle(j["output"])
        self._save()
        events.publish("jobs", {"removed": [job_id]})
        return True

    def clear(self, kind=None, delete_outputs=False):
        with self.lock:
            ids = [i for i, j in self.jobs.items() if (not kind or j["kind"] == kind) and j["status"] not in ("queued", "running")]
            removed = [self.jobs.pop(i) for i in ids]
        if delete_outputs:
            for j in removed:
                if j.get("output"):
                    recycle(j["output"])
        self._save()
        events.publish("jobs", {"removed": ids})
        return len(ids)

    def cancel(self, job_id):
        with self.lock:
            j = self.jobs.get(job_id)
            if not j:
                return
            j["_cancel"] = True
            p = j.get("_proc")
        if p and p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass

    def _push(self, j):
        events.publish("jobs", {"items": [self._public(j)]})

    # ── Création ────────────────────────────────────────────────────────
    def _new(self, kind, src, title, params):
        j = {"id": uuid.uuid4().hex[:12], "kind": kind, "source": src, "name": os.path.basename(src),
             "title": title, "params": params, "status": "queued", "progress": 0.0, "speed": "", "eta": "",
             "output": "", "output_size": "", "source_size": human_size(os.path.getsize(src)) if os.path.isfile(src) else "",
             "reduction": None, "error": "", "created": time.time(), "finished": None}
        with self.lock:
            self.jobs[j["id"]] = j
        self._push(j)
        return j

    def _out_path(self, src, suffix, ext):
        s = settings.get()
        folder = os.path.dirname(src) if s.get("jobs_output", "same") == "same" else places.folder_for("audio" if ext in AUDIO else "image" if ext == "gif" else "video", s)
        places.prepare(folder)
        base = os.path.splitext(os.path.basename(src))[0]
        return unique_path(os.path.join(folder, f"{base}{suffix}.{ext}"))

    def _h264(self):
        pref = settings.get().get("hw_accel", "auto")
        hw = tools.hw_encoders() if pref != "none" else []
        if pref in ("nvenc", "qsv", "amf") and pref in hw:
            return f"h264_{pref}"
        if pref == "auto" and hw:
            return f"h264_{hw[0]}"
        return "libx264"

    def convert(self, src, fmt, options=None):
        options = options or {}
        if not tools.ffmpeg_path():
            raise RuntimeError("FFmpeg est introuvable (Paramètres › Moteurs).")
        fmt = fmt.lower()
        if fmt == "gif":
            title = "GIF animé"
        else:
            title = f"Conversion en {fmt.upper()}"
        j = self._new("convert", src, title, {"format": fmt, **options})
        threading.Thread(target=self._run_convert, args=(j,), daemon=True).start()
        return self._public(j)

    def compress(self, src, options):
        if not tools.ffmpeg_path():
            raise RuntimeError("FFmpeg est introuvable (Paramètres › Moteurs).")
        target = options.get("target_mb")
        title = f"Compression → {target} Mo" if target else "Compression"
        j = self._new("compress", src, title, options)
        threading.Thread(target=self._run_compress, args=(j,), daemon=True).start()
        return self._public(j)

    # ── Exécution ───────────────────────────────────────────────────────
    def _run_convert(self, j):
        src = j["source"]
        p = j["params"]
        fmt = p["format"]
        ext = fmt
        args = []
        vf = []
        if p.get("resolution"):
            vf.append(f"scale=-2:{int(p['resolution'])}")
        if fmt == "gif":
            fps = int(p.get("fps") or 12)
            width = int(p.get("width") or 480)
            args = ["-vf", f"fps={fps},scale={width}:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4", "-loop", "0"]
            vf = []
        elif fmt in AUDIO:
            args = list(AUDIO[fmt])
            if p.get("audio_bitrate") and fmt in ("mp3", "m4a", "aac", "opus"):
                args = [a for a in args if a not in ("-q:a", "0")]
                args += ["-b:a", f"{int(p['audio_bitrate'])}k"]
        elif fmt in VIDEO:
            enc = self._h264()
            args = [a.replace("{h264}", enc) for a in VIDEO[fmt]]
            if "{h264}" in " ".join(VIDEO[fmt]):
                args += _quality_args(enc, int(p.get("crf") or 20))
        else:
            args = ["-c", "copy"]
        if vf:
            args = ["-vf", ",".join(vf)] + args
        trim = []
        if p.get("start"):
            trim += ["-ss", str(p["start"])]
        if p.get("end"):
            trim += ["-to", str(p["end"])]
        out = self._out_path(src, "_converti" if fmt != "gif" else "", ext)
        self._ffmpeg(j, ["-i", src] + trim + args, out)

    def _run_compress(self, j):
        src = j["source"]
        p = j["params"]
        info = tools.probe(src)
        dur = info.get("duration") or 0
        ext = (os.path.splitext(src)[1].lstrip(".") or "mp4").lower()
        if ext not in ("mp4", "mkv", "mov"):
            ext = "mp4"
        codec = p.get("codec", "h264")
        enc = self._h264() if codec == "h264" else "libx265"
        args = []
        vf = []
        if p.get("resolution"):
            vf.append(f"scale=-2:'min({int(p['resolution'])},ih)'")
        if p.get("fps"):
            args += ["-r", str(int(p["fps"]))]
        abr = int(p.get("audio_kbps") or 128)
        two_pass = None
        if p.get("target_mb") and dur:
            # Débit calculé pour tenir dans la taille visée (marge de 5 % pour l'enveloppe du conteneur)
            total_kbps = float(p["target_mb"]) * 8 * 1024 * 0.95 / dur
            abr = int(min(abr, max(32, total_kbps * 0.18)))
            vbr = max(30, int(total_kbps - abr))
            j["params"]["computed_kbps"] = vbr
            j["params"]["computed_audio_kbps"] = abr
            if enc in ("libx264", "libx265"):
                # Encodage en 2 passes : taille finale fidèle à la cible
                log_base = os.path.join(paths.CACHE_DIR, "pass_" + j["id"])
                rate = ["-c:v", enc, "-b:v", f"{vbr}k", "-preset", "medium"]
                if enc == "libx265":
                    args += rate + ["-maxrate", f"{int(vbr * 1.3)}k", "-bufsize", f"{int(vbr * 2)}k"]
                else:
                    two_pass = (rate + ["-pass", "1", "-passlogfile", log_base], rate + ["-pass", "2", "-passlogfile", log_base])
            else:
                args += ["-c:v", enc, "-b:v", f"{vbr}k", "-maxrate", f"{int(vbr * 1.3)}k", "-bufsize", f"{int(vbr * 2)}k"]
        else:
            crf = COMPRESS_PRESETS.get(p.get("quality", "balanced"), 26)
            if codec == "h265":
                crf += 4
            args += ["-c:v", enc] + _quality_args(enc, crf, p.get("speed", "medium"))
        tail = []
        if enc == "libx265":
            tail += ["-tag:v", "hvc1"]
        if p.get("remove_audio"):
            tail += ["-an"]
        else:
            tail += ["-c:a", "aac", "-b:a", f"{abr}k"]
        if ext in ("mp4", "mov"):
            tail += ["-movflags", "+faststart"]
        pre = ["-vf", ",".join(vf)] if vf else []
        out = self._out_path(src, "_compressé", ext)
        if two_pass:
            self._ffmpeg(j, ["-i", src] + pre + args + two_pass[0] + ["-an", "-f", "null"], os.devnull if os.name != "nt" else "NUL",
                         duration=dur, prange=(0, 45), final=False)
            if j["status"] == "running":
                self._ffmpeg(j, ["-i", src] + pre + args + two_pass[1] + tail, out, duration=dur, prange=(45, 100))
            for f in os.listdir(paths.CACHE_DIR):
                if f.startswith("pass_" + j["id"]):
                    try:
                        os.remove(os.path.join(paths.CACHE_DIR, f))
                    except OSError:
                        pass
        else:
            self._ffmpeg(j, ["-i", src] + pre + args + tail, out, duration=dur)
        if j["status"] == "done":
            try:
                o, n = os.path.getsize(src), os.path.getsize(out)
                j["reduction"] = round((1 - n / o) * 100, 1) if o else None
                self._push(j)
                self._save()
            except OSError:
                pass

    def _ffmpeg(self, j, args, out, duration=None, prange=(0, 100), final=True):
        with self._sem:
            if j.get("_cancel"):
                j.update(status="cancelled")
                self._push(j)
                self._save()
                return
            dur = duration if duration is not None else (tools.probe(j["source"]).get("duration") or 0)
            p = j["params"]
            if p.get("start") or p.get("end"):
                try:
                    st = _secs(p.get("start") or 0)
                    en = _secs(p.get("end")) if p.get("end") else dur
                    dur = max(0.1, en - st)
                except Exception:
                    pass
            cmd = [tools.ffmpeg_path(), "-hide_banner", "-y", "-nostats", "-progress", "pipe:1", "-loglevel", "error"] + args + [out]
            j["status"] = "running"
            j.setdefault("started", time.time())
            if final:
                j["output"] = out
            self._push(j)
            span = (prange[1] - prange[0]) / 100.0
            err_tail = []
            try:
                proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                        encoding="utf-8", errors="replace")
                j["_proc"] = proc

                def read_err():
                    for line in proc.stderr:
                        err_tail.append(line.rstrip())
                        del err_tail[:-20]
                threading.Thread(target=read_err, daemon=True).start()
                t0 = time.time()
                last = 0
                for line in proc.stdout:
                    k, _, v = line.strip().partition("=")
                    if k in ("out_time_us", "out_time_ms") and v.isdigit() and dur:
                        done = int(v) / 1_000_000
                        pct = max(0.0, min(99.9, done * 100 / dur))
                        el = time.time() - t0
                        speed = done / el if el > 0 else 0
                        j["progress"] = round(min(99.9, prange[0] + pct * span), 1)
                        j["speed"] = f"×{speed:.1f}" if speed else ""
                        remaining = (dur - done) / speed if speed > 0 else None
                        if remaining is not None and final is False:
                            remaining += dur / speed   # 2ᵉ passe à venir
                        j["eta"] = fmt_eta(remaining) if remaining is not None else ""
                        if time.time() - last > 0.35:
                            last = time.time()
                            self._push(j)
                proc.wait()
                if j.get("_cancel"):
                    j.update(status="cancelled", error="")
                    try:
                        os.remove(out)
                    except OSError:
                        pass
                elif proc.returncode != 0:
                    raise RuntimeError("\n".join(err_tail[-8:]) or f"FFmpeg a échoué (code {proc.returncode})")
                elif final:
                    j.update(status="done", progress=100.0, speed="", eta="",
                             output_size=human_size(os.path.getsize(out)) if os.path.isfile(out) else "")
            except Exception as e:
                j.update(status="error", error=str(e)[:800])
            finally:
                j.pop("_proc", None)
                if final or j["status"] != "running":
                    j["finished"] = time.time()
                    self._push(j)
                    self._save()
                if final and j["status"] == "done":
                    events.toast(f"{j['title']} terminée : {os.path.basename(out)}", "success", action={"open": out})


def _quality_args(enc, q, speed="medium"):
    """Paramètres de qualité constante adaptés à chaque encodeur (logiciel ou GPU)."""
    if enc in ("libx264", "libx265"):
        return ["-crf", str(q), "-preset", speed]
    if "nvenc" in enc:
        return ["-rc", "vbr", "-cq", str(q + 2), "-b:v", "0", "-preset", "p5"]
    if "qsv" in enc:
        return ["-global_quality", str(q + 2), "-look_ahead", "0"]
    if "amf" in enc:
        return ["-rc", "cqp", "-qp_i", str(q + 2), "-qp_p", str(q + 4)]
    return []


def _secs(v):
    if isinstance(v, (int, float)):
        return float(v)
    parts = [float(x) for x in str(v).strip().split(":")]
    t = 0.0
    for x in parts:
        t = t * 60 + x
    return t


manager = None


def get_manager():
    global manager
    if manager is None:
        manager = JobManager()
    return manager
