"""The built-in self-test (also run on the packaged EXE in CI) must pass against the local server."""
from hyperdownload import selftest


def test_builtin_self_test_passes(tmp_path):
    report = tmp_path / "report.txt"
    assert selftest.run(report=report, timeout=120) == 0
    text = report.read_text(encoding="utf-8")
    assert "PASS range (segmented)" in text
    assert "PASS no range support" in text
    assert "RESULT: OK" in text
