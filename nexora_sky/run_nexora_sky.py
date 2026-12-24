"""PyInstaller entry point: launches the desktop GUI with no terminal needed."""
import sys

from nexora_sky.cli import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["gui"]))
