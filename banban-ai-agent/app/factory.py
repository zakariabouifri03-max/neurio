"""Wire all services together (used by UI, CLI and tests)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .agent.engine import AgentEngine
from .agent.tools import ToolContext
from .browser.engine import BrowserEngine
from .coding.terminal import TerminalRunner
from .computer.driver import build_driver
from .config import Settings, default_db_path, workspace_dir
from .core.events import EventBus
from .database.db import Database
from .files.manager import FileManager
from .memory.store import MemoryStore
from .models.registry import build_provider
from .security.permissions import EmergencyStop, PermissionManager


@dataclass
class AppServices:
    settings: Settings
    db: Database
    memory: MemoryStore
    permissions: PermissionManager
    stop: EmergencyStop
    bus: EventBus
    ctx: ToolContext
    engine: AgentEngine
    files: FileManager
    terminal: TerminalRunner
    browser: BrowserEngine
    driver: object
    workspace: Path

    def close(self) -> None:
        try:
            self.browser.close()
        except Exception:
            pass
        try:
            self.db.close()
        except Exception:
            pass


def _allowed_roots(settings: Settings, workspace: Path) -> list[Path]:
    roots = [workspace]
    home = Path.home()
    for name in ("Desktop", "Documents", "Downloads"):
        p = home / name
        if p.is_dir():
            roots.append(p)
    # project root (useful in dev / tests): parent of workspace
    roots.append(workspace.parent)
    # de-dup, keep order
    seen, out = set(), []
    for r in roots:
        rp = r.resolve()
        if rp not in seen:
            seen.add(rp); out.append(rp)
    return out


def build_services(settings: Settings | None = None, confirm=None,
                   db_path: Path | None = None, workspace: Path | None = None,
                   browser_driver=None, provider=None) -> AppServices:
    settings = settings or Settings.load()
    workspace = (workspace or workspace_dir()).resolve() if isinstance(workspace, (str, Path)) else Path(workspace or workspace_dir()).resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "reports").mkdir(exist_ok=True)
    (workspace / "downloads").mkdir(exist_ok=True)

    db = Database(db_path or default_db_path())
    memory = MemoryStore(db)
    bus = EventBus()
    stop = EmergencyStop()
    permissions = PermissionManager(
        confirm=confirm, require_confirmation=settings.require_confirmation_for_sensitive)

    files = FileManager(_allowed_roots(settings, workspace), permissions=permissions)
    terminal = TerminalRunner(workspace, permissions=permissions,
                              timeout_s=settings.terminal_timeout_s)
    browser = BrowserEngine(workspace / "downloads", headless=settings.browser_headless,
                            driver=browser_driver)
    driver = build_driver(settings, emergency_stop=stop)
    prov = provider or build_provider(settings)

    ctx = ToolContext(settings=settings, provider=prov, files=files, terminal=terminal,
                      browser=browser, driver=driver, memory=memory, db=db, workspace=workspace)
    engine = AgentEngine(ctx, permissions, stop, bus=bus)

    # audit every tool-level sensitive decision
    def _audit(event):
        if event.type in ("approval.requested", "approval.resolved"):
            db.audit("security", event.type, str(event.data)[:300])
    bus.subscribe_all(_audit)

    return AppServices(settings=settings, db=db, memory=memory, permissions=permissions,
                       stop=stop, bus=bus, ctx=ctx, engine=engine, files=files,
                       terminal=terminal, browser=browser, driver=driver, workspace=workspace)
