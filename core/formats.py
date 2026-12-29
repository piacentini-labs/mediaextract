"""
Le « plan de sortie » : à partir des pistes réellement proposées par le site et du choix de
l'utilisateur, décide QUELLES pistes prendre, CE QU'IL FAUT convertir, et COMBIEN pèsera le fichier.

La même fonction sert à l'écran (prévision) et au téléchargement (exécution) : ce qui est
annoncé est donc ce qui est fait.

Choix (tous facultatifs) :
  content    both | mute | audio
  quality    best | 144…4320 (« 1080 » = 1080p, y compris pour une vidéo verticale 1080×1920)
  container  auto | mp4 | mkv | webm | mov | avi | flv | wmv | 3gp       (vidéo)
             original | mp3 | m4a | aac | opus | ogg | flac | wav | alac  (son)
  vcodec     auto | h264 | h265 | vp9 | av1
  acodec     auto | aac | opus | mp3 | flac
  abr        auto | débit audio en kb/s
  lang       '' | code de langue de la piste son
"""

STD = [144, 240, 360, 480, 720, 1080, 1440, 2160, 4320]
VIDEO_CONTAINERS = ("mp4", "mkv", "webm", "mov", "avi", "flv", "wmv", "3gp")
AUDIO_CONTAINERS = ("mp3", "m4a", "aac", "opus", "ogg", "flac", "wav", "alac")
V_NAMES = {"h264": "H.264", "h265": "H.265", "vp9": "VP9", "vp8": "VP8", "av1": "AV1", "mpeg4": "MPEG-4", "wmv": "WMV", "?": "codec inconnu"}
A_NAMES = {"aac": "AAC", "opus": "Opus", "mp3": "MP3", "flac": "FLAC", "vorbis": "Vorbis", "ac3": "AC-3", "eac3": "E-AC-3",
           "pcm": "PCM", "alac": "ALAC", "wma": "WMA", "?": "codec inconnu"}

# Codecs que chaque conteneur accepte sans conversion
FITS_V = {"mp4": {"h264", "h265", "av1", "vp9"}, "mov": {"h264", "h265"}, "webm": {"vp9", "vp8", "av1"},
          "avi": set(), "flv": {"h264"}, "wmv": set(), "3gp": {"h264"},
          "mkv": {"h264", "h265", "av1", "vp9", "vp8", "mpeg4"}}
FITS_A = {"mp4": {"aac", "mp3", "opus", "ac3", "eac3", "flac"}, "mov": {"aac", "mp3"}, "webm": {"opus", "vorbis"}, "avi": {"mp3"},
          "flv": {"aac", "mp3"}, "wmv": set(), "3gp": {"aac"},
          "mkv": {"aac", "mp3", "opus", "vorbis", "flac", "ac3", "eac3"}}
# Codec produit quand une conversion est inévitable
MAKE_V = {"mp4": "h264", "mov": "h264", "mkv": "h264", "webm": "vp9", "avi": "h264", "flv": "h264", "wmv": "wmv", "3gp": "h264"}
MAKE_A = {"mp4": "aac", "mov": "aac", "mkv": "aac", "webm": "opus", "avi": "mp3", "flv": "aac", "wmv": "wma", "3gp": "aac"}
AUDIO_CODEC = {"mp3": "mp3", "m4a": "aac", "aac": "aac", "opus": "opus", "ogg": "vorbis", "flac": "flac", "wav": "pcm", "alac": "alac"}
LOSSLESS = {"flac": 850, "alac": 880, "pcm": 1411}

# Débit vidéo confortable en H.264 à 30 i/s (kb/s)
H264_KBPS = {144: 150, 240: 300, 360: 650, 480: 1100, 720: 2300, 1080: 4300, 1440: 8500, 2160: 17000, 4320: 45000}
EFFICIENCY = {"h264": 1.0, "mpeg4": 1.4, "wmv": 1.4, "h265": 0.62, "vp9": 0.66, "vp8": 1.1, "av1": 0.52, "?": 1.0}


def vfam(c):
    c = str(c or "").lower()
    if c in ("", "?", "unknown"):
        return "?"
    if c == "none":
        return "none"
    for keys, fam in ((("avc", "h264", "x264"), "h264"), (("hev", "hvc", "h265", "bytevc1", "x265"), "h265"), (("vp9", "vp09"), "vp9"),
                      (("vp8", "vp08"), "vp8"), (("av01", "av1"), "av1"), (("mp4v", "mpeg4", "xvid", "divx"), "mpeg4"), (("wmv",), "wmv")):
        if c.startswith(keys):
            return fam
    return c


def afam(c):
    c = str(c or "").lower()
    if c in ("", "?", "unknown"):
        return "?"
    if c == "none":
        return "none"
    if c.startswith(("mp4a.40.34", "mp4a.6b", "mp4a.69")) or c.startswith("mp3"):
        return "mp3"
    for keys, fam in ((("mp4a", "aac"), "aac"), (("opus",), "opus"), (("vorbis",), "vorbis"), (("flac",), "flac"), (("ec-3", "eac3"), "eac3"),
                      (("ac-3", "ac3"), "ac3"), (("pcm",), "pcm"), (("alac",), "alac"), (("wma",), "wma")):
        if c.startswith(keys):
            return fam
    return c


def level(w, h):
    """Définition « commerciale » : 1080 pour 1920×1080, 1080×1920 (vertical) ou 1920×800 (cinéma)."""
    w, h = int(w or 0), int(h or 0)
    if not w or not h:
        return h or w
    val = max(min(w, h), round(max(w, h) * 9 / 16)) if max(w, h) / min(w, h) > 1.5 else min(w, h)
    best = min(STD, key=lambda s: abs(s - val))
    return best if abs(best - val) <= best * 0.09 else val


def label(lv, fps=0):
    n = {2160: "4K", 4320: "8K"}.get(lv, f"{lv}p")
    return n + (f" {int(round(fps))}" if fps and fps > 33 else "")


def _usable(f):
    return not f.get("has_drm") and f.get("ext") != "mhtml" and not (f.get("vcodec") == "none" and f.get("acodec") == "none")


def tracks(info):
    """Sépare les pistes proposées en (vidéo, son). Une piste vidéo peut déjà contenir le son (muxed)."""
    vids, auds = [], []
    fmts = info.get("formats") or ([info] if info.get("url") else [])
    for i, f in enumerate(fmts):
        if not _usable(f):
            continue
        t = {"id": str(f.get("format_id") or i), "i": i, "ext": f.get("ext") or "", "tbr": f.get("tbr") or 0, "size": f.get("filesize") or 0,
             "approx": f.get("filesize_approx") or 0, "m3u8": "m3u8" in str(f.get("protocol") or ""),
             "lang": f.get("language") or "", "lp": f.get("language_preference") if f.get("language_preference") is not None else -1,
             "note": f.get("format_note") or ""}
        if f.get("vcodec") == "none":
            t.update(acodec=afam(f.get("acodec")), abr=f.get("abr") or f.get("tbr") or 0, drc="drc" in t["id"].lower())
            auds.append(t)
        else:
            w, h = f.get("width") or 0, f.get("height") or 0
            t.update(w=w, h=h, level=level(w, h), fps=f.get("fps") or 0, vcodec=vfam(f.get("vcodec")), vbr=f.get("vbr") or 0,
                     muxed=f.get("acodec") != "none", acodec=afam(f.get("acodec")), abr=f.get("abr") or 0,
                     hdr=(f.get("dynamic_range") or "SDR") != "SDR")
            vids.append(t)
    return vids, auds


def _size(t, dur):
    """(octets, exact ?)"""
    if t.get("size"):
        return t["size"], True
    if t.get("approx"):
        return t["approx"], False
    if t.get("tbr") and dur:
        return t["tbr"] * 125 * dur, False
    return 0, False


def _pick_audio(auds, codec=None, lang=""):
    if not auds:
        return None
    pool = [a for a in auds if not a["drc"]] or auds
    if lang:
        pool = [a for a in pool if a["lang"].lower().startswith(lang.lower())] or pool
    top = max(a["lp"] for a in pool)
    pool = [a for a in pool if a["lp"] == top] if not lang else pool
    if codec:
        same = [a for a in pool if a["acodec"] == codec]
        # Une piste native, même un peu moins riche, vaut mieux qu'une conversion — sauf si elle est nettement plus pauvre.
        best = max((a["abr"] for a in pool), default=0)
        same = [a for a in same if a["abr"] >= best * 0.6] or ([] if best else same)
        pool = same or pool
    return max(pool, key=lambda a: (a["abr"], bool(a["size"]), not a["m3u8"], a["i"]))


def video_kbps(lv, fps, codec, src=None, dur=0):
    """Débit cible d'une conversion : confortable, mais jamais gonflé inutilement par rapport à la source."""
    ref = min(H264_KBPS, key=lambda k: abs(k - (lv or 720)))
    base = H264_KBPS[ref] * (1.4 if (fps or 0) > 33 else 1) * EFFICIENCY.get(codec, 1)
    if src:
        sz, _ = _size(src, dur)
        s = src.get("vbr") or (sz / 125 / dur if sz and dur else src.get("tbr") or 0)
        if s:
            base = min(base, max(120, s * EFFICIENCY.get(codec, 1) / EFFICIENCY.get(src["vcodec"], 1) * 1.2))
    return int(base)


def clean_choice(c):
    c = dict(c or {})
    out = {"content": c.get("content") or "both", "quality": str(c.get("quality") or "best"), "container": (c.get("container") or "auto").lower(),
           "vcodec": (c.get("vcodec") or "auto").lower(), "acodec": (c.get("acodec") or "auto").lower(),
           "abr": str(c.get("abr") or "auto"), "lang": c.get("lang") or ""}
    if out["content"] == "audio":
        if out["container"] not in AUDIO_CONTAINERS + ("original",):
            out["container"] = "mp3"
    else:
        if out["container"] not in VIDEO_CONTAINERS + ("auto",):
            out["container"] = "auto"
        # Un débit audio (128, 192, 320…) n'est pas une définition d'image : sinon « 128 » donnait une vidéo minuscule.
        if not out["quality"].isdigit() or int(out["quality"]) in (64, 96, 128, 160, 192, 256, 320):
            out["quality"] = "best"
    if not out["abr"].isdigit():
        out["abr"] = "auto"
    return out


def plan(info, choice, fraction=1.0):
    c = clean_choice(choice)
    vids, auds = tracks(info)
    dur = (info.get("duration") or 0) * fraction
    full = info.get("duration") or 0
    if c["content"] == "audio":
        return _plan_audio(c, vids, auds, dur, full, fraction)
    if not vids:
        if auds:
            p = _plan_audio(dict(c, content="audio", container="m4a"), vids, auds, dur, full, fraction)
            p["warnings"].insert(0, "Ce lien ne contient que du son : il sera enregistré en M4A.")
            return p
        return {"ok": False, "error": "Aucune piste vidéo ou son exploitable sur ce lien.", "warnings": [], "notes": []}

    warnings, notes = [], []
    # 1. Définition : la plus proche en dessous de la demande, sinon la plus petite disponible
    levels = sorted({v["level"] for v in vids})
    if c["quality"] == "best":
        lv = levels[-1]
    else:
        want = int(c["quality"])
        under = [x for x in levels if x <= want]
        lv = under[-1] if under else levels[0]
        if lv != want and lv:
            notes.append(f"{label(want)} n'existe pas pour cette vidéo : {label(lv)} sera utilisé.")
    pool = [v for v in vids if v["level"] == lv]

    # 2. Codec vidéo et conteneur
    cont, want_v = c["container"], c["vcodec"]
    have = {v["vcodec"] for v in pool}
    if want_v != "auto":
        order = [want_v]
    elif cont == "webm":
        order = ["vp9", "av1", "vp8"]
    elif cont == "mkv":
        order = []                                    # la meilleure piste du site, quel que soit le codec
    else:
        order = ["h264", "h265", "vp9", "av1"]        # du plus lisible au plus récent
    pick_from = pool
    for o in order:
        if o in have:
            pick_from = [v for v in pool if v["vcodec"] == o]
            break
    wants_audio = c["content"] == "both"
    if wants_audio and not auds and any(v["muxed"] for v in pool):
        pick_from = [v for v in pick_from if v["muxed"]] or [v for v in pool if v["muxed"]]
    v = max(pick_from, key=lambda t: (min(t["fps"] or 0, 60), not (t["muxed"] and auds), bool(t["size"]), not t["m3u8"], t["i"]))

    if cont == "auto":
        out_v = want_v if want_v != "auto" else v["vcodec"]
        if c["acodec"] in ("opus",) and out_v in ("vp9", "av1"):
            cont = "webm"
        elif c["acodec"] in ("auto", "aac", "mp3") and out_v in ("h264", "h265", "av1", "?"):
            cont = "mp4"
        elif out_v == "vp9" and c["acodec"] == "auto":
            cont = "webm"
        else:
            cont = "mkv"

    if want_v != "auto" and v["vcodec"] != want_v:
        v_out, v_act = want_v, "convert"
        if v["vcodec"] == "?":
            v_act = "check"
    elif v["vcodec"] == "?":
        v_out, v_act = "?", "check"
    elif v["vcodec"] in FITS_V[cont]:
        v_out, v_act = v["vcodec"], "copy"
    else:
        v_out, v_act = MAKE_V[cont], "convert"
    if v_out not in FITS_V[cont] and v_act != "check" and not (v_act == "convert" and v_out == MAKE_V[cont]):
        old = cont
        cont = "mkv"
        warnings.append(f"Le format {old.upper()} n'accepte pas {V_NAMES.get(v_out, v_out)} : le fichier sera en MKV.")

    # 3. Piste son
    a, a_out, a_act, a_kbps = None, "none", "none", 0
    if wants_audio:
        want_a = c["acodec"]
        if want_a == "auto":
            want_a = {"mkv": None, "webm": "opus"}.get(cont, MAKE_A[cont])
        elif want_a not in FITS_A[cont] and want_a != MAKE_A[cont]:
            if cont in ("webm", "mov", "avi", "flv", "wmv", "3gp") and c["container"] != "auto":
                warnings.append(f"Le format {cont.upper()} n'accepte pas le son {A_NAMES.get(want_a, want_a)} : {A_NAMES[MAKE_A[cont]]} sera utilisé.")
                want_a = MAKE_A[cont]
        src_a = v if v["muxed"] else _pick_audio(auds, want_a, c["lang"])
        if src_a is None:
            warnings.append("Cette vidéo n'a pas de son à la source.")
        else:
            a = None if v["muxed"] else src_a
            sc = src_a["acodec"]
            target = want_a or (sc if sc in FITS_A[cont] else MAKE_A[cont])
            if sc == "?":
                a_out, a_act = target, "check"
            elif sc == target and (c["abr"] == "auto" or not src_a["abr"] or int(c["abr"]) >= src_a["abr"] * 0.95):
                a_out, a_act = sc, "copy"
            else:
                a_out, a_act = target, "convert"
            if a_act == "copy":
                a_kbps = src_a["abr"]
            else:
                a_kbps = LOSSLESS.get(a_out) or (int(c["abr"]) if c["abr"] != "auto" else max(128, min(192, round((src_a["abr"] or 160) * 1.1))))

    # 4. Poids final
    vs, v_exact = _size(v, full)
    if v["muxed"] and wants_audio and v_act != "convert" and a_act != "convert":
        size, exact = vs, v_exact
    else:
        kb = video_kbps(v["level"], v["fps"], v_out, v, full) if v_act == "convert" else 0
        vb = kb * 125 * full if kb else vs
        if a is not None and a_act in ("copy", "check"):
            asz, a_exact = _size(a, full)
        else:
            asz, a_exact = (a_kbps * 125 * full if a_act != "none" else 0), a_act == "none"
        size, exact = vb + asz, v_exact and a_exact and v_act == "copy"
        if v["muxed"] and not wants_audio and exact:
            exact = False
        if not vb:
            size = 0
    size *= fraction
    exact = exact and fraction == 1.0

    if v_act == "convert":
        warnings.append(f"{V_NAMES.get(v_out, v_out)} n'existe pas en {label(lv)} sur ce site : l'image sera convertie depuis {V_NAMES.get(v['vcodec'], v['vcodec'])} (plus long)."
                        if want_v != "auto" else f"L'image sera convertie en {V_NAMES.get(v_out, v_out)} pour le format {cont.upper()} (plus long).")
    if want_v == "auto" and v_act == "copy" and v_out in ("vp9", "av1") and cont in ("mp4", "webm") and c["container"] != "webm":
        lower = [x["level"] for x in vids if x["vcodec"] == "h264"]
        notes.append(f"En {label(lv)}, le site ne propose pas H.264 : l'image reste en {V_NAMES[v_out]}." + (f" Pour un vieux lecteur ou une TV, prenez {label(max(lower))} (H.264)." if lower and max(lower) < lv else ""))
    if fraction < 1 and v_act == "copy":
        v_act = "check"
        v_out = v_out if want_v != "auto" or cont == "webm" else "h264"      # couper à l'image près oblige à réencoder l'extrait
        notes.append(f"L'extrait est coupé à l'image près : son image est réencodée{' en H.264' if v_out == 'h264' else ''}, le poids réel peut varier.")
    fmt = v["id"] + (f"+{a['id']}" if a else "")
    return {"ok": True, "strict": want_v != "auto", "error": "", "content": c["content"], "format": fmt, "container": cont, "level": lv, "label": label(lv, v["fps"]) if lv else "Qualité du site",
            "w": v["w"], "h": v["h"], "fps": v["fps"], "hdr": v["hdr"], "vcodec": v_out, "v_action": v_act, "v_src": v["vcodec"],
            "v_kbps": video_kbps(v["level"], v["fps"], v_out if v_out != "?" else "h264", v, full) if v_act in ("convert", "check") else 0,
            "acodec": a_out, "a_action": a_act, "a_kbps": int(a_kbps or 0), "a_src": (a or v)["acodec"] if a_act != "none" else "none",
            "lang": (a or {}).get("lang", ""), "size": int(size), "exact": bool(exact and size), "duration": dur,
            "compat": compat(cont, v_out, a_out), "warnings": warnings, "notes": notes,
            "available_v": sorted(have - {"?"}), "available_a": sorted({x["acodec"] for x in (auds or pool)} - {"?", "none"})}


def _plan_audio(c, vids, auds, dur, full, fraction):
    warnings, notes = [], []
    cont = c["container"]
    want = AUDIO_CODEC.get(cont)
    src = _pick_audio(auds, want, c["lang"])
    muxed = None
    if src is None:
        m = [v for v in vids if v["muxed"]]
        if not m:
            return {"ok": False, "error": "Ce lien ne contient pas de son.", "warnings": [], "notes": []}
        muxed = min(m, key=lambda t: (-(t["abr"] or 0), _size(t, full)[0] or 1e15, t["i"]))
        src = muxed
        if len(m) and not muxed["abr"]:
            muxed = src = max(m, key=lambda t: t["i"])
    sc, sabr = src["acodec"], src["abr"] or 0
    if cont == "original":
        want = sc
        cont = {"aac": "m4a", "opus": "opus", "vorbis": "ogg", "mp3": "mp3", "flac": "flac"}.get(sc, "m4a" if sc == "?" else "mka")
        act = "copy"
    elif sc == want and (c["abr"] == "auto" or not sabr or int(c["abr"]) >= sabr * 0.95):
        act = "copy"
    else:
        act = "check" if sc == "?" else "convert"
    if act == "copy":
        kbps = sabr
        size, exact = (0, False) if muxed else _size(src, full)
        if not size:
            size, exact = (kbps or 128) * 125 * full, False
    else:
        kbps = LOSSLESS.get(want) or (int(c["abr"]) if c["abr"] != "auto" else 192)
        size, exact = kbps * 125 * full, False
        if want == "pcm":
            notes.append("WAV est très lourd et ne gagne rien en qualité par rapport à la source.")
        elif want in LOSSLESS:
            notes.append(f"{A_NAMES[want]} garde tout, mais la source du site est déjà compressée{f' (≈ {round(sabr)} kb/s)' if sabr else ''}.")
        elif sabr and kbps > sabr * 1.6:
            notes.append(f"La source est à ≈ {round(sabr)} kb/s : {kbps} kb/s fait un fichier plus lourd sans meilleur son. « Son d'origine » est plus léger et identique.")
    return {"ok": True, "error": "", "content": "audio", "format": src["id"], "container": cont, "level": 0, "label": "Son", "w": 0, "h": 0, "fps": 0, "hdr": False,
            "vcodec": "none", "v_action": "none", "v_src": "none", "v_kbps": 0, "acodec": want if want else sc, "a_action": act, "a_kbps": int(kbps or 0), "a_src": sc,
            "lang": src["lang"], "size": int(size * fraction), "exact": bool(exact and size and fraction == 1.0), "duration": dur,
            "compat": compat(cont, "none", want or sc), "warnings": warnings, "notes": notes, "available_v": [],
            "available_a": sorted({x["acodec"] for x in (auds or [src])} - {"?", "none"}), "original": c["container"] == "original"}


def compat(cont, v, a):
    """Où le fichier se lira : all (partout) | recent (appareils récents) | vlc (VLC conseillé) | check (vérifié après réception)."""
    if v == "?" or a == "?":
        return "check"
    if v == "none":
        return "all" if cont in ("mp3", "m4a", "aac", "wav") else "recent" if cont in ("flac", "opus", "alac") else "vlc"
    if cont in ("mp4", "mov") and v == "h264" and a in ("aac", "mp3", "none"):
        return "all"
    if cont in ("mp4", "webm") or (cont == "mkv" and v in ("h264", "h265")):
        return "recent"
    return "vlc"


def tiles(info, choice, fraction=1.0):
    """Une tuile par définition disponible, avec le poids que donnerait le choix en cours."""
    vids, _ = tracks(info)
    out = []
    for lv in sorted({v["level"] for v in vids}, reverse=True):
        if not lv:
            continue
        same = [v for v in vids if v["level"] == lv]
        p = plan(info, dict(choice or {}, quality=str(lv), content=(choice or {}).get("content") if (choice or {}).get("content") != "audio" else "both"), fraction)
        out.append({"value": str(lv), "label": label(lv, max(v["fps"] for v in same)), "hdr": any(v["hdr"] for v in same),
                    "codecs": sorted({v["vcodec"] for v in same} - {"?"}), "size": p.get("size", 0), "exact": p.get("exact", False),
                    "convert": p.get("v_action") == "convert"})
    # « 128 » et « 320 » (débits audio) ne sont jamais des définitions d'image proposées
    return [t for t in out if int(t["value"]) not in (128, 192, 256, 320)] or out


def languages(info):
    _, auds = tracks(info)
    seen = {}
    for a in auds:
        if a["lang"] and a["lang"] not in seen:
            seen[a["lang"]] = {"code": a["lang"], "original": a["lp"] >= 10 or "original" in a["note"].lower()}
        elif a["lang"] and (a["lp"] >= 10 or "original" in a["note"].lower()):
            seen[a["lang"]]["original"] = True
    return sorted(seen.values(), key=lambda x: (not x["original"], x["code"]))
