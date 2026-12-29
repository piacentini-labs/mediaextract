#!/bin/sh
# Lance MediaExtract avec le Python du système (3.11 ou plus récent).
ici=$(dirname "$(readlink -f "$0")")
prog="$ici/programme"; [ -d "$prog" ] || prog="$ici"
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    msg="MediaExtract a besoin de Python 3.11 ou plus récent (paquet « python3 »)."
    (command -v zenity >/dev/null && zenity --error --text="$msg") || (command -v notify-send >/dev/null && notify-send MediaExtract "$msg")
    echo "$msg" >&2; exit 1
fi
PYTHONPATH="$prog/site-packages" exec python3 "$prog/MediaExtract.pyw" "$@"
