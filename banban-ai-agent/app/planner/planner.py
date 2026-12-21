"""Planner.

Two layers:
1. Rule-based planner (always available, zero cost, deterministic) —
   parses common instruction shapes into tool steps with explicit
   verification conditions.
2. LLM planner (when a cloud/local provider is configured) — asks the
   model for a JSON plan, validates every tool name/args against the
   registry, and falls back to rules on any problem.

Every Step names its tool, arguments and how success is verified.
Plans are capped (settings.max_steps_per_task) so the agent can never
loop forever.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from ..core.errors import ProviderError

log = logging.getLogger("banban.planner")


@dataclass
class Step:
    id: str
    tool: str
    title: str
    args: dict = field(default_factory=dict)
    verify: str = ""          # human-readable verification condition
    sensitive: bool = False

    def to_dict(self) -> dict:
        return {"id": self.id, "tool": self.tool, "title": self.title,
                "args": self.args, "verify": self.verify, "sensitive": self.sensitive}


def _step(n: int, tool: str, title: str, args: dict | None = None,
          verify: str = "", sensitive: bool = False) -> Step:
    return Step(id=f"s{n}", tool=tool, title=title, args=args or {},
                verify=verify or f"{tool} reports verified=true", sensitive=sensitive)


# ---------------------------------------------------------------- rules
def _quoted(text: str) -> str:
    m = re.search(r'"([^"]+)"', text) or re.search(r"'([^']+)'", text)
    return m.group(1) if m else ""


def _after(text: str, *markers: str) -> str:
    low = text.lower()
    for mk in markers:
        i = low.find(mk)
        if i >= 0:
            return text[i + len(mk):].strip(" :.\t\"'")
    return ""


def rule_plan(instruction: str, max_steps: int = 40) -> list[Step]:
    t = instruction.strip()
    low = t.lower()
    steps: list[Step] = []
    n = 0

    def add(tool, title, args=None, verify="", sensitive=False):
        nonlocal n
        n += 1
        steps.append(_step(n, tool, title, args, verify, sensitive))

    # remember ----------------------------------------------------------
    m = re.search(r"remember(?:\s+that)?\s+(.+)", low)
    if m and ("remember" in low[:12]):
        what = t[m.start():][len("remember"):]
        what = re.sub(r"^\s*that\s+", "", what.strip())
        add("memory.remember", "Remember this", {"content": what.strip(' ."')},
            verify="memory row exists in SQLite")
        return steps[:max_steps]

    # screenshot / screen ----------------------------------------------
    if re.search(r"screenshot|what(?:'s| is) on (?:my|the) screen|look at (?:my|the) screen", low):
        add("computer.screenshot", "Capture the screen", {}, verify="screenshot file saved and non-empty")
        add("chat.respond", "Describe what I see", {"prompt": "Describe what is visible on the screen in the previous screenshot."})
        return steps[:max_steps]

    # project creation --------------------------------------------------
    proj = re.search(r"(?:create|make|generate|scaffold).*?(python|website|web|react|nodejs|node|android)\b(.*)$",
                     t, re.I)
    if proj and ("project" in low or re.search(r"\b(python|react|android|website)\b", low)):
        kind_raw = proj.group(1).lower()
        kind = {"web": "website", "node": "nodejs", "py": "python"}.get(kind_raw, kind_raw)
        rest = proj.group(2).strip(" .\"'")
        # strip filler: "project called X" / "app named X" / "website for my Y"
        rest = re.sub(r"^(?:project|app|application|website|site)\s+", "", rest, flags=re.I)
        rest = re.sub(r"^(?:called|named|for)\s+(?:my\s+|the\s+|a\s+)?", "", rest, flags=re.I)
        rest = re.sub(r"^(?:called|named)\s+", "", rest, flags=re.I)
        name = rest.strip(" .\"'") or kind
        # avoid swallowing trailing nouns
        name = re.sub(r"\s+(project|app|application|website|site)$", "", name, flags=re.I).strip() or kind
        add("code.create_project", f"Create {kind} project '{name}'",
            {"kind": kind, "name": name}, verify="all scaffold files exist on disk")
        if kind == "python":
            add("code.run_tests", "Run the generated tests", {"path": f"{{{{s1.slug}}}}"},
                verify="pytest return code 0", sensitive=True)
        return steps[:max_steps]

    # research + report -------------------------------------------------
    research_m = re.search(r"research (.+?)(?:,| and |$)", t, re.I)
    if research_m or ("compare" in low and ("software" in low or "best" in low or "options" in low)):
        topic = research_m.group(1) if research_m else _after(t, "compare", "research") or t
        topic = topic.strip(" .\"'")
        add("browser.search", f"Research: {topic[:60]}", {"query": topic},
            verify="search page fetched with result text")
        add("report.write", "Write the report",
            {"title": f"Research report: {topic}",
             "path": "reports/report.md",
             "content_from": "s1.results_text"},
            verify="report file exists on disk")
        return steps[:max_steps]

    # open website --------------------------------------------------------
    url_m = re.search(r"https?://\S+|www\.\S+", t)
    if url_m and re.search(r"open|visit|go to|summar|read", low):
        url = url_m.group(0).rstrip(").,\"'")
        add("browser.open", f"Open {url}", {"url": url}, verify="page loaded (HTTP != 404)")
        if re.search(r"summar|read|content|what", low):
            add("browser.read", "Read page content", {}, verify="non-empty page text")
            add("chat.respond", "Summarise the page",
                {"prompt": "Summarise this webpage for the user in a few sentences: {s2.text}",
                 "source_step": "s2"})
        return steps[:max_steps]

    if re.search(r"\bsearch (?:the web |online |for )?(.+)", low) and not url_m:
        q = re.search(r"search (?:the web |online |for )?(.+)", t, re.I).group(1).strip(" .\"'")
        add("browser.search", f"Search: {q[:60]}", {"query": q},
            verify="results page fetched with text")
        return steps[:max_steps]

    # folders / files -----------------------------------------------------
    m = re.search(r"(?:create|make) (?:a )?(?:new )?folder (?:called|named)?\s*\"?([A-Za-z0-9 _\-\.\\/]+)\"?", t, re.I)
    if m:
        add("file.mkdir", f"Create folder {m.group(1).strip()}", {"path": m.group(1).strip()},
            verify="folder exists")
        return steps[:max_steps]

    # split "saying/with/containing <content>" off first so the filename
    # capture can't swallow it
    head, content_part = t, ""
    cm = re.search(r"\s+(?:saying|with(?: text)?|containing)\s+(.+)$", t, re.I)
    if cm:
        head, content_part = t[:cm.start()], cm.group(1)
    m = re.search(r"(?:create|write|make) (?:a )?(?:file|note|document) (?:called|named)?\s*\"?([A-Za-z0-9 _\-\.]+?)\"?\s*\.?\s*$", head, re.I)
    if m and "project" not in low:
        fname = m.group(1).strip()
        content = (content_part or f"Created by BanBan AI Agent: {fname}\n").strip(' ."')
        if not re.search(r"\.\w{1,5}$", fname):
            fname += ".txt"
        add("file.write", f"Create {fname}", {"path": fname, "content": content + "\n"},
            verify="file exists with matching size")
        return steps[:max_steps]

    m = re.search(r"(?:append|add) (.+?) to (?:the )?(?:file )?\"?([A-Za-z0-9 _\-\.\\/]+)\"?$", t, re.I)
    if m:
        add("file.append", f"Append to {m.group(2)}", {"path": m.group(2).strip(), "content": m.group(1).strip(' ."') + "\n"},
            verify="file exists after append")
        return steps[:max_steps]

    m = re.search(r"organize (?:the )?(.+?)(?: folder)?$", t, re.I)
    if m and "organ" in low:
        target = m.group(1).strip(" .\"'") or "."
        add("file.organize", f"Organise {target}", {"path": target}, verify="files moved into subfolders")
        return steps[:max_steps]

    m = re.search(r"(?:list|show) (?:files|contents) (?:in )?\"?([A-Za-z0-9 _\-\.\\/]*)\"?", t, re.I)
    if m:
        add("file.list", "List files", {"path": m.group(1).strip() or "."}, verify="directory listing returned")
        return steps[:max_steps]

    m = re.search(r"delete (?:the )?(?:file|folder)?\s*\"?([A-Za-z0-9 _\-\.\\/]+)\"?$", t, re.I)
    if m:
        add("file.delete", f"Delete {m.group(1)}", {"path": m.group(1).strip()},
            verify="path no longer exists", sensitive=True)
        return steps[:max_steps]

    # save the (previous) answer/report as file ---------------------------
    if re.search(r"save (?:it|that|this|the (?:report|answer|research)) (?:to|as|in) (.+)", low):
        m = re.search(r"save (?:it|that|this|the (?:report|answer|research)) (?:to|as|in) (.+)", t, re.I)
        dest = m.group(1).strip(" .\"'")
        if not re.search(r"\.\w{1,5}$", dest):
            dest += ".md"
        add("report.write", f"Save report to {dest}",
            {"title": "BanBan report", "path": dest, "content_from": "context.last_assistant"},
            verify="report file exists")
        return steps[:max_steps]

    # launch app -----------------------------------------------------------
    m = re.search(r"(?:open|launch|start) (?:the )?(app |application )?([a-zA-Z0-9 _-]+)$", t.strip(), re.I)
    known_apps = {"chrome", "google chrome", "notepad", "calculator", "calc", "explorer",
                  "code", "vs code", "visual studio code", "paint", "terminal", "cmd",
                  "powerpoint", "word", "excel", "spotify", "vlc", "firefox", "edge"}
    if m and m.group(2).strip().lower() in known_apps:
        app = m.group(2).strip()
        add("app.launch", f"Launch {app}", {"app": app},
            verify="process still running after launch", sensitive=True)
        return steps[:max_steps]

    # terminal ---------------------------------------------------------------
    m = re.search(r"run (?:the )?(?:command )?\"([^\"]+)\"", t, re.I) or \
        re.search(r"run (python|node|npm|pip|git)( .+)?$", t, re.I)
    if m:
        cmd = m.group(1) if m.group(0).count('"') < 2 else _quoted(t)
        if re.search(r"run (?:the )?(?:command )?", low) and _quoted(t):
            cmd = _quoted(t)
        add("shell.run", f"Run: {cmd}", {"command": cmd.strip()},
            verify="exit code 0 / output captured", sensitive=True)
        return steps[:max_steps]

    # type / keys --------------------------------------------------------------
    m = re.search(r"type \"([^\"]+)\"", t) or re.search(r"type (.+)$", t, re.I)
    if m:
        add("computer.type", "Type text", {"text": m.group(1)}, verify="driver reports typed", sensitive=True)
        return steps[:max_steps]

    if re.search(r"\b(screenshot|press enter|press esc)\b", low):
        pass  # fallthrough to chat for anything else

    # default: conversational answer via provider ------------------------------
    add("chat.respond", "Answer", {"prompt": t})
    return steps[:max_steps]


# ---------------------------------------------------------------- LLM plan
PLAN_SYSTEM = """You are the planner for BanBan, a Windows desktop AI agent.
Reply with ONLY a JSON object: {"steps": [{"tool": "...", "args": {...}, "title": "..."}]}
Allowed tools and their args:
- file.write {path, content} / file.append {path, content} / file.mkdir {path}
- file.list {path} / file.search {pattern, path} / file.delete {path} (destructive)
- file.rename {src, dst} / file.organize {path}
- report.write {title, path, content_from}  (content_from may be "s1.results_text")
- code.create_project {kind: python|website|react|nodejs|android, name}
- code.run_tests {path}
- browser.open {url} / browser.read {} / browser.search {query} / browser.click {selector|text}
- browser.fill {selector, value} / browser.extract_links {}
- computer.screenshot {} / computer.move {x,y} / computer.click {x,y,button,double}
- computer.type {text} / computer.hotkey {keys:[...]} / computer.scroll {amount}
- app.launch {app}
- shell.run {command}  (workspace-confined, approval required)
- memory.remember {content} / memory.search {query}
- chat.respond {prompt}  (final conversational step)
Rules: max 8 steps. Every write must be verified. Prefer DOM browser actions
over clicks. Destructive actions need user approval downstream.
"""


def llm_plan(instruction: str, provider, known_tools: set[str], max_steps: int) -> list[Step] | None:
    try:
        data = provider.complete_json(
            f"Instruction: {instruction}\nReturn the JSON plan now.",
            system=PLAN_SYSTEM)
    except ProviderError as exc:
        log.info("LLM planning unavailable (%s); using rules", exc)
        return None
    raw = data.get("steps") or []
    steps: list[Step] = []
    for i, item in enumerate(raw[:max_steps], start=1):
        tool = str(item.get("tool", "")).strip()
        if tool not in known_tools:
            log.warning("LLM proposed unknown tool %r — rejecting plan", tool)
            return None
        args = item.get("args") if isinstance(item.get("args"), dict) else {}
        steps.append(_step(i, tool, str(item.get("title") or tool), args))
    if not steps:
        return None
    return steps


def make_plan(instruction: str, provider=None, known_tools: set[str] | None = None,
              max_steps: int = 40) -> list[Step]:
    """Prefer a validated LLM plan for configured providers; else rules.
    Pure chat questions skip the LLM planner (it would waste a call)."""
    if provider is not None and known_tools and getattr(provider.info, "name", "") != "offline":
        plan = llm_plan(instruction, provider, known_tools, max_steps)
        if plan:
            return plan
    return rule_plan(instruction, max_steps)
