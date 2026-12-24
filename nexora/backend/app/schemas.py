"""API request/response schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    conversation_id: str | None = None
    content: str = Field(min_length=1, max_length=60000)
    model_id: str | None = None
    mode: Literal["chat", "coding", "agent"] = "chat"
    project_id: str | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=16, le=4096)
    use_retrieval: bool = True
    use_memory: bool = True
    attachment_ids: list[str] = Field(default_factory=list)


class ConversationCreate(BaseModel):
    title: str = "New conversation"
    mode: Literal["chat", "coding", "agent"] = "chat"
    model_id: str | None = None
    project_id: str | None = None


class ConversationUpdate(BaseModel):
    title: str | None = None
    model_id: str | None = None
    project_id: str | None = None


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    language: str = "python"


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    language: str | None = None


class FileWrite(BaseModel):
    path: str = Field(min_length=1, max_length=400)
    content: str = Field(default="", max_length=2_000_000)


class MemoryCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    tags: list[str] = Field(default_factory=list)
    pinned: bool = False


class MemoryUpdate(BaseModel):
    content: str | None = None
    tags: list[str] | None = None
    pinned: bool | None = None


class AgentObjective(BaseModel):
    objective: str = Field(min_length=1, max_length=8000)
    project_id: str | None = None
    model_id: str | None = None
    auto_approve_safe: bool = True


class ApprovalDecision(BaseModel):
    decision: Literal["approve", "deny"]


class SandboxCommand(BaseModel):
    command: str = Field(min_length=1, max_length=2000)
    project_id: str | None = None


class EvalRequest(BaseModel):
    model_id: str | None = None
    suite: Literal["core", "coding", "all"] = "core"
    max_tokens: int = Field(default=128, ge=16, le=512)


class SettingUpdate(BaseModel):
    value: str


class ModelInfo(BaseModel):
    id: str
    name: str
    provider: str
    quant: str
    approx_ram_gb: float
    available: bool
    is_default: bool = False
    recommended: bool = False
    description: str = ""
    path: str | None = None
    capabilities: list[str] = Field(default_factory=list)
    reason: str | None = None


class ChatEvent(BaseModel):
    type: str
    data: dict[str, Any] = Field(default_factory=dict)
