"""Entry point used by PyInstaller and by `python run.py`.

`--self-test` runs the engine check without loading Qt, so it works on machines without a display.
"""
import sys


def _main() -> int:
    if "--self-test" in sys.argv[1:]:
        from hyperdownload.selftest import main as self_test
        return self_test(sys.argv[1:])
    from hyperdownload.app import main
    return main()


if __name__ == "__main__":
    sys.exit(_main())
