"""Notifications Windows natives (centre de notifications), sans console visible."""
import logging
import subprocess
import sys
import threading
from xml.sax.saxutils import escape

log = logging.getLogger("notify")

_PS = r"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml(@'
<toast><visual><binding template="ToastGeneric"><text>{title}</text><text>{body}</text></binding></visual><audio silent="true"/></toast>
'@)
$app = '{{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($xml))
"""


def windows_toast(title, body):
    if sys.platform.startswith("linux"):
        try:
            subprocess.Popen(["notify-send", "-a", "MediaExtract", title, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
        return
    if sys.platform != "win32":
        return

    def run():
        try:
            script = _PS.format(title=escape(title[:120]), body=escape(body[:240]))
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
                           capture_output=True, timeout=20)
        except Exception as e:
            log.debug("toast : %s", e)
    threading.Thread(target=run, daemon=True).start()
