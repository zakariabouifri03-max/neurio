"""Entry point used by PyInstaller and by `python run.py`."""
import sys

from hyperdownload.app import main

if __name__ == "__main__":
    sys.exit(main())
