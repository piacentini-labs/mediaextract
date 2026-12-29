# MediaExtract — point d'entrée sans console (ouvert par pythonw.exe, signé par la Python Software Foundation).
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import launcher  # noqa: E402

launcher.main(sys.argv[1:])
