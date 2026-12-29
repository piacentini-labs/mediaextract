# sitecustomize des éditions Windows : MediaExtract.exe est le pythonw.exe officiel, signé, sous un autre nom.
# Lancé seul (double-clic), il se relance avec le programme ; ainsi, rien n'est compilé ni modifié.
import os
import sys

if len(sys.orig_argv) == 1 and os.path.basename(sys.executable).lower() == "mediaextract.exe":
    import subprocess
    here = os.path.dirname(sys.executable)
    subprocess.Popen([sys.executable, os.path.join(here, "programme", "MediaExtract.pyw")], cwd=here)
    os._exit(0)
