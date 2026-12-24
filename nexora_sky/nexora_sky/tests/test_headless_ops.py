import os
from nexora_sky.core.types import ActionStatus


def test_create_folder_and_write_read_file(ctx):
    r = ctx.computer.operate("CREATE_FOLDER", name="Demo")
    assert r.ok and os.path.isdir(r.data["path"])
    w = ctx.computer.operate("WRITE_FILE", path=os.path.join(r.data["path"], "a.txt"), content="hi")
    assert w.ok and os.path.isfile(w.data["path"])
    rd = ctx.computer.operate("READ_FILE", path=w.data["path"])
    assert rd.ok and rd.data["text"] == "hi"


def test_find_file(ctx):
    r = ctx.computer.operate("CREATE_FOLDER", name="Finder")
    ctx.computer.operate("WRITE_FILE", path=os.path.join(r.data["path"], "report-final.txt"), content="x")
    f = ctx.computer.operate("FIND_FILE", pattern="report-final*")
    assert f.ok and f.data["matches"], f


def test_run_command_real_exit_code(ctx, python_exe):
    ok = ctx.computer.operate("RUN_COMMAND", command=f'"{python_exe}" -c "print(41+1)"')
    assert ok.ok and "42" in ok.data["stdout"]
    bad = ctx.computer.operate("RUN_COMMAND", command=f'"{python_exe}" -c "import sys; sys.exit(3)"')
    assert not bad.ok and bad.data["returncode"] == 3


def test_clipboard_roundtrip(ctx):
    w = ctx.computer.operate("WRITE_CLIPBOARD", text="nexora")
    r = ctx.computer.operate("READ_CLIPBOARD")
    if w.status == ActionStatus.UNSUPPORTED:
        assert r.status == ActionStatus.UNSUPPORTED  # honest, not faked
    else:
        assert r.ok and r.data["text"] == "nexora"


def test_gui_ops_are_unsupported_headless_not_faked(ctx):
    if ctx.computer.platform_name == "Windows":
        return
    r = ctx.computer.operate("CLICK_ELEMENT", name="OK")
    assert r.status == ActionStatus.UNSUPPORTED and not r.ok


def test_path_escape_is_blocked(ctx):
    r = ctx.computer.operate("WRITE_FILE", path="/etc/nexora_should_not_write", content="x")
    assert not r.ok
