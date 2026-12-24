"""Core type definitions shared across NEXORA SKY agents and services."""
from __future__ import annotations

import enum
from dataclasses import dataclass, field, asdict
from typing import Any, Optional, Dict, List


# --------------------------------------------------------------------------
# Agents
# --------------------------------------------------------------------------
class Agent(enum.Enum):
    CORE = "core"
    PLANNER = "planner"
    VISION = "vision"
    COMPUTER = "computer"
    BROWSER = "browser"
    CODER = "coder"
    REASONER = "reasoner"
    MEMORY = "memory"
    VERIFIER = "verifier"
    SECURITY = "security"


# --------------------------------------------------------------------------
# Action lifecycle: the prompt mandates a strict distinction between
# "action requested" -> "action executed" -> "action verified".
# --------------------------------------------------------------------------
class ActionStatus(enum.Enum):
    REQUESTED = "requested"      # a command was issued
    EXECUTED = "executed"        # the command ran and returned
    VERIFIED = "verified"        # a verifier confirmed the intended effect
    FAILED = "failed"            # the command errored
    UNSUPPORTED = "unsupported"  # not available on this platform/backend


@dataclass
class OperationResult:
    """Structured result returned by every computer-control operation."""
    action: str
    status: ActionStatus
    ok: bool
    detail: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    evidence: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    agent: str = "computer"
    timestamp: float = field(default=0.0)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d


# --------------------------------------------------------------------------
# Task / step state machine
# --------------------------------------------------------------------------
class TaskStatus(enum.Enum):
    PENDING = "pending"
    PLANNING = "planning"
    RUNNING = "running"
    PAUSED = "paused"
    RECOVERING = "recovering"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    SKIPPED = "skipped"
    WAITING = "waiting"


@dataclass
class TaskStep:
    id: str
    description: str
    agent: str
    tool: str = ""
    args: Dict[str, Any] = field(default_factory=dict)
    status: StepStatus = StepStatus.PENDING
    depends_on: List[str] = field(default_factory=list)
    attempts: int = 0
    max_attempts: int = 3
    result: Optional[Dict[str, Any]] = None
    notes: str = ""


@dataclass
class Task:
    id: str
    goal: str
    status: TaskStatus = TaskStatus.PENDING
    steps: List[TaskStep] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)
    created_at: float = 0.0
    updated_at: float = 0.0
    plan_summary: str = ""


# --------------------------------------------------------------------------
# Model capability registry
# --------------------------------------------------------------------------
class ModelModality(enum.Enum):
    TEXT = "text"
    VISION = "vision"
    EMBEDDING = "embedding"
    OCR = "ocr"


class ModelRole(enum.Enum):
    PLANNER = "planner"
    REASONER = "reasoner"
    CODER = "coder"
    CHAT = "chat"
    VISION = "vision"
    GENERIC = "generic"


@dataclass
class ModelCapability:
    """Verified capability profile of a local model."""
    name: str
    path: str
    format: str                 # gguf | onnx | offline | unknown
    roles: List[ModelRole] = field(default_factory=list)
    modalities: List[ModelModality] = field(default_factory=list)
    params_billions: Optional[float] = None
    quant: Optional[str] = None
    vram_mb_estimate: int = 0
    context_length: int = 4096
    available: bool = True
    notes: str = ""


@dataclass
class Message:
    role: str                   # user | assistant | system | tool
    content: str
    meta: Dict[str, Any] = field(default_factory=dict)


@dataclass
class StepResult:
    """The outcome an agent returns after executing a step."""
    ok: bool
    status: ActionStatus
    detail: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    evidence: Dict[str, Any] = field(default_factory=dict)
    verify: Optional[Dict[str, Any]] = None  # verification criteria for the verifier
    agent: str = "agent"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "status": self.status.value if isinstance(self.status, ActionStatus) else str(self.status),
            "detail": self.detail,
            "data": self.data,
            "evidence": self.evidence,
            "verify": self.verify,
            "agent": self.agent,
        }



def now_ts() -> float:
    import time
    return time.time()
