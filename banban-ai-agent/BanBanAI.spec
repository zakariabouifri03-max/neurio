# PyInstaller spec — run on Windows:  python -m PyInstaller BanBanAI.spec
# Produces dist/BanBanAI/BanBanAI.exe (onedir). For a single-file exe use:
#   python scripts/build.py --onefile
from PyInstaller.utils.hooks import collect_all

datas, binaries, hidden = [], [], []
for pkg in ("keyring",):
    try:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hidden += h
    except Exception:
        pass

hidden += [
    "app.ui.main_window", "app.ui.worker", "app.ui.theme",
    "app.browser.engine", "app.computer.windows_uia",
    "pywinauto", "pywinauto.keyboard", "pywinauto.mouse",
    "win32api", "win32con", "win32gui",
    "playwright.sync_api",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas + [("assets/icons/banban.ico", "assets/icons")],
    hiddenimports=hidden,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="BanBanAI",
    console=False,          # windowed desktop app
    icon="assets/icons/banban.ico",
)
coll = COLLECT(exe, a.binaries, a.datas, name="BanBanAI")
