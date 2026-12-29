"""Mise au format finale : contrôle du fichier reçu, puis conversion seulement de ce qui n'est pas conforme au plan."""
import logging
import os
import subprocess
import threading

from . import formats, settings, tools

log = logging.getLogger("transcode")
_slots = threading.Semaphore(1)      # une conversion vidéo à la fois : l'ordinateur reste utilisable
SOFT = {"h264": "libx264", "h265": "libx265", "vp9": "libvpx-vp9", "av1": "libsvtav1", "wmv": "wmv2"}
A_ENC = {"aac": "aac", "mp3": "libmp3lame", "opus": "libopus", "vorbis": "libvorbis", "flac": "flac", "alac": "alac", "wma": "wmav2", "pcm": "pcm_s16le"}


class Stopped(Exception):
    pass


def video_encoders(codec):
    """Encodeurs à essayer, carte graphique d'abord (selon le réglage), logiciel ensuite."""
    pref = settings.get().get("hw_accel", "auto")
    out = []
    if codec in ("h264", "h265") and pref != "none":
        for hw in ([pref] if pref != "auto" else ["nvenc", "qsv", "amf"]):
            enc = f"{'h264' if codec == 'h264' else 'hevc'}_{hw}"
            if tools.encoder_ok(enc):
                out.append(enc)
                break
    if codec == "av1" and not tools.encoder_ok("libsvtav1"):
        return ["libaom-av1"]            # plus lent, mais présent dans les FFmpeg allégés
    return out + [SOFT[codec]]


def _venc(enc, codec, kbps):
    a = ["-c:v", enc, "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.5)}k", "-bufsize", f"{kbps * 2}k"]
    if enc in ("libx264", "libx265"):
        a += ["-preset", "medium" if enc == "libx264" else "fast"]
    elif enc == "libvpx-vp9":
        a += ["-row-mt", "1", "-cpu-used", "4", "-deadline", "good"]
    elif enc == "libsvtav1":
        a = ["-c:v", enc, "-b:v", f"{kbps}k", "-preset", "8"]
    elif enc == "libaom-av1":
        a = ["-c:v", enc, "-b:v", f"{kbps}k", "-cpu-used", "8", "-row-mt", "1"]
    elif enc == "wmv2":
        a = ["-c:v", enc, "-b:v", f"{kbps}k"]
    elif enc.endswith("_nvenc"):
        a += ["-preset", "p5"]
    return a + ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-pix_fmt", "nv12" if enc.endswith("_qsv") else "yuv420p"]


def run(args, out, dur, on_pct, stopped):
    cmd = [tools.ffmpeg_path(), "-hide_banner", "-nostdin", "-y", "-nostats", "-progress", "pipe:1", "-loglevel", "error"] + args + [out]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    err = []
    th = threading.Thread(target=lambda: err.extend(p.stderr.read().splitlines()[-8:]), daemon=True)
    th.start()
    try:
        for line in p.stdout:
            if stopped():
                p.kill()
                raise Stopped()
            k, _, v = line.strip().partition("=")
            if k == "out_time_us" and v.isdigit() and dur:
                on_pct(min(99.9, int(v) / 10000 / dur))
        p.wait()
        th.join(5)
        if p.returncode:
            raise RuntimeError("Conversion impossible : " + ("\n".join(err) or f"code {p.returncode}"))
    except BaseException:
        if p.poll() is None:
            p.kill()
            p.wait()
        try:
            os.remove(out)
        except OSError:
            pass
        raise


def describe(path):
    i = tools.probe(path)
    size = os.path.getsize(path)
    return {"container": os.path.splitext(path)[1].lstrip(".").lower(), "w": i.get("width") or 0, "h": i.get("height") or 0, "fps": i.get("fps") or 0,
            "vcodec": formats.vfam(i.get("vcodec")) if i.get("vcodec") else "none", "acodec": formats.afam(i.get("acodec")) if i.get("acodec") else "none",
            "a_kbps": round((i.get("abitrate") or 0) / 1000), "duration": i.get("duration") or 0, "size": size}


def finalize(path, p, on_phase, on_pct, stopped):
    """Compare le fichier au plan, corrige si besoin. Renvoie (chemin, description)."""
    d = describe(path)
    if d["vcodec"] == "none" and d["acodec"] == "none":
        return path, d                                # sonde impossible : on ne touche à rien
    if p["content"] == "audio":
        lossless = p["acodec"] in formats.LOSSLESS
        if p["a_action"] == "convert" and not lossless and d["a_kbps"] > p["a_kbps"] * 1.2 and d["acodec"] == p["acodec"]:
            on_phase("Réglage du débit du son")
            return _replace(path, d["container"], ["-i", path, "-map", "0:a:0", "-map", "0:v?", "-c:v", "copy", "-map_metadata", "0", "-disposition:v", "attached_pic",
                                                   "-c:a", A_ENC[p["acodec"]], "-b:a", f"{p['a_kbps']}k"], d, on_pct, stopped)
        return path, d

    cont = p["container"]
    want_v = p["vcodec"]
    if want_v == "?":
        want_v = d["vcodec"] if d["vcodec"] in formats.FITS_V[cont] else formats.MAKE_V[cont]
        if cont in ("mp4", "mov") and d["vcodec"] == "?":
            want_v = "h264"
    want_a = "none" if p["content"] == "mute" else p["acodec"]
    v_ok = d["vcodec"] == "none" or (d["vcodec"] == want_v and p["v_action"] != "convert")
    if p["v_action"] == "check" and not p.get("strict") and d["vcodec"] in formats.FITS_V[cont]:
        v_ok = True                                  # un extrait déjà réencodé dans un codec accepté est gardé tel quel
    a_ok = d["acodec"] == want_a or d["acodec"] == "none"
    if want_a not in ("none", "pcm") and p["a_action"] == "convert" and d["acodec"] == want_a and d["a_kbps"] > p["a_kbps"] * 1.2:
        a_ok = False
    if v_ok and a_ok and d["container"] == cont:
        return path, d
    args = ["-i", path, "-map", "0:V:0", "-map_metadata", "0"]
    if want_a != "none":
        args += ["-map", "0:a:0?"] + (["-c:a", "copy"] if a_ok else ["-c:a", A_ENC[want_a], "-b:a", f"{p['a_kbps'] or 160}k"])
    if cont in ("mp4", "mov"):
        args += ["-map", "0:s?", "-c:s", "mov_text", "-movflags", "+faststart"]
    elif cont == "mkv":
        args += ["-map", "0:s?", "-c:s", "copy"]
    tag = ["-tag:v", "hvc1"] if want_v == "h265" and cont in ("mp4", "mov") else []
    if v_ok:
        on_phase("Préparation du fichier " + cont.upper() if a_ok else "Conversion du son en " + formats.A_NAMES.get(want_a, want_a))
        return _replace(path, cont, args + ["-c:v", "copy"] + tag, d, on_pct, stopped)
    kbps = p.get("v_kbps") or formats.video_kbps(formats.level(d["w"], d["h"]), d["fps"], want_v)
    on_phase("En attente de la conversion précédente")
    while not _slots.acquire(timeout=0.5):
        if stopped():
            raise Stopped()
    try:
        last = None
        for enc in video_encoders(want_v):
            on_phase(f"Conversion en {formats.V_NAMES.get(want_v, want_v)}" + (" (carte graphique)" if "_" in enc else ""))
            try:
                return _replace(path, cont, args + _venc(enc, want_v, kbps) + tag, d, on_pct, stopped)
            except RuntimeError as e:
                log.warning("%s : %s", enc, e)
                last = e
        raise last
    finally:
        _slots.release()


def _replace(path, ext, args, d, on_pct, stopped):
    base = os.path.splitext(path)[0]
    tmp = f"{base}.conversion.{ext}"
    run(args, tmp, d["duration"], on_pct, stopped)
    final = f"{base}.{ext}"
    os.replace(tmp, final)
    if os.path.normcase(final) != os.path.normcase(path):
        os.remove(path)
    return final, describe(final)
