"""Modular skill architecture.

A skill is a reusable, versioned procedure with declared permissions, the tools
it uses, validation, and error-recovery guidance. Skills can be added without
touching the core: drop a JSON file in the skills directory or register a
builtin. The planner can match a goal to a skill to expand its step list.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .builtin import BUILTIN_SKILLS


@dataclass
class Skill:
    id: str
    name: str
    version: str = "1.0.0"
    description: str = ""
    permissions: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    instructions: str = ""
    validation: str = ""
    error_recovery: str = ""
    keywords: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id, "name": self.name, "version": self.version,
            "description": self.description, "permissions": self.permissions,
            "tools": self.tools, "instructions": self.instructions,
            "validation": self.validation, "error_recovery": self.error_recovery,
            "keywords": self.keywords,
        }


class SkillRegistry:
    def __init__(self) -> None:
        self._skills: Dict[str, Skill] = {}
        for s in BUILTIN_SKILLS:
            self.register(Skill(**s))

    def register(self, skill: Skill) -> None:
        self._skills[skill.id] = skill

    def load_from_dir(self, directory: str) -> int:
        if not os.path.isdir(directory):
            return 0
        n = 0
        for fn in os.listdir(directory):
            if fn.endswith(".json"):
                try:
                    with open(os.path.join(directory, fn), "r", encoding="utf-8") as fh:
                        data = json.load(fh)
                    self.register(Skill(**data))
                    n += 1
                except Exception:
                    pass
        return n

    def get(self, skill_id: str) -> Optional[Skill]:
        return self._skills.get(skill_id)

    def list(self) -> List[Skill]:
        return list(self._skills.values())

    def match(self, goal: str) -> Optional[Skill]:
        g = (goal or "").lower()
        best: Optional[Skill] = None
        best_score = 0
        for s in self._skills.values():
            score = sum(1 for k in s.keywords if k.lower() in g)
            if score > best_score:
                best_score = score
                best = s
        return best if best_score > 0 else None


def load_builtin_skills() -> List[Skill]:
    return [Skill(**s) for s in BUILTIN_SKILLS]
