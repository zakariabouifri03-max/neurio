"""Command-line entry point: ``nexora-sky {gui,run,models,memory,skills}``."""
from __future__ import annotations

import argparse
import json
import sys


def _runtime(args):
    from .core.build_runtime import build_runtime
    return build_runtime(profile_dir=args.profile, auto_approve=args.auto_approve)


def cmd_run(args) -> int:
    from .orchestrator.orchestrator import Orchestrator
    ctx = _runtime(args)
    task = Orchestrator(ctx).execute_goal(args.goal)
    for s in task.steps:
        print(f"[{s.status.value:8}] {s.agent}:{s.tool} {s.notes}")
    print(f"TASK {task.status.value}")
    return 0 if task.status.value == "completed" else 1


def cmd_models(args) -> int:
    ctx = _runtime(args)
    print(json.dumps(ctx.models.list_models(), indent=2))
    return 0


def cmd_memory(args) -> int:
    ctx = _runtime(args)
    for w in ctx.memory.recall(args.query or "", limit=args.limit):
        print(json.dumps(w))
    return 0


def cmd_skills(args) -> int:
    ctx = _runtime(args)
    for s in ctx.skills.list():
        print(f"{s.id:24} v{s.version}  {s.description}")
    return 0


def cmd_gui(args) -> int:
    from .desktop import run_app
    return run_app(profile_dir=args.profile)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="nexora-sky")
    p.add_argument("--profile", default=None, help="profile directory (config, memory, logs)")
    p.add_argument("--auto-approve", action="store_true",
                   help="auto-approve confirmation gates (testing only)")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="execute a natural-language goal")
    r.add_argument("goal")
    r.set_defaults(fn=cmd_run)
    m = sub.add_parser("models", help="list discovered local models")
    m.set_defaults(fn=cmd_models)
    me = sub.add_parser("memory", help="recall stored workflows")
    me.add_argument("query", nargs="?", default="")
    me.add_argument("--limit", type=int, default=10)
    me.set_defaults(fn=cmd_memory)
    s = sub.add_parser("skills", help="list skills")
    s.set_defaults(fn=cmd_skills)
    g = sub.add_parser("gui", help="launch the desktop application")
    g.set_defaults(fn=cmd_gui)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
