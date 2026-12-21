from app.database.db import Database
from app.memory.store import MemoryStore
from app.security.permissions import scrub_secret, PermissionManager, EmergencyStop
from app.security import credentials


def test_memory_crud_and_search(tmp_path):
    db = Database(tmp_path / "t.db")
    mem = MemoryStore(db)
    mem.remember("preference", "invoices", "Invoices folder is on the Desktop")
    mem.remember("note", "pets", "The cat is called Mochi")
    mid = mem.remember("note", "temp", "temporary")
    assert mem.delete(mid) is True
    hits = mem.search("invoices folder")
    assert hits and hits[0]["key"] == "invoices"
    assert mem.update(hits[0]["id"], "Invoices moved to Documents") is True
    assert mem.get_preference("missing") == ""
    db.close()


def test_secrets_are_scrubbed_before_storage(tmp_path):
    db = Database(tmp_path / "t.db")
    db.remember("note", "k", "my key is sk-1234567890abcdef and password=hunter2")
    row = db.list_memories()[0]
    assert "sk-1234567890abcdef" not in row["content"]
    assert "hunter2" not in row["content"]
    assert "[REDACTED]" in row["content"]
    db.close()


def test_scrub_variants():
    assert "ghp_" not in scrub_secret("token ghp_1234567890abc")
    assert "Bearer" not in scrub_secret("Authorization: Bearer abcdef123456") or "[REDACTED]" in scrub_secret("Authorization: Bearer abcdef123456")


def test_permission_denies_sensitive_without_confirm():
    pm = PermissionManager(confirm=None)
    assert pm.is_sensitive("file.delete", {"path": "x"}) is True
    assert pm.approve("file.delete", {"path": "x"}) is False
    assert pm.approve("file.list", {"path": "."}) is True  # non-sensitive passes


def test_permission_confirm_callback():
    seen = []
    pm = PermissionManager(confirm=lambda t, d: seen.append((t, d)) or True)
    assert pm.approve("shell.run", {"command": "ls"}) is True
    assert seen


def test_emergency_stop_flag():
    stop = EmergencyStop()
    assert not stop.is_stopped
    stop.stop()
    assert stop.is_stopped
    stop.reset()
    assert not stop.is_stopped


def test_credentials_roundtrip_memory_fallback():
    # On CI there may be a real keyring; roundtrip must work either way.
    name = "banban-test-secret"
    try:
        credentials.set_secret(name, "s3cr3t-value")
        assert credentials.get_secret(name) == "s3cr3t-value"
    finally:
        credentials.delete_secret(name)
    assert credentials.get_secret(name) is None
