import type {
  AgentRun, Attachment, Conversation, EvalRun, HardwareProfile, Memory,
  ModelInfo, Project, ProjectFile,
} from './types'

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  })
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try { detail = (await res.json()).detail || detail } catch { /* ignore */ }
    throw new Error(detail)
  }
  return res.json()
}

export const api = {
  health: () => req<{ status: string; version: string; models: Record<string, unknown> }>('/api/system/health'),
  hardware: () => req<HardwareProfile>('/api/system/hardware'),
  models: () => req<{ models: ModelInfo[]; default_model: string; status: Record<string, unknown>; hardware_tier: string; recommended: string[] }>('/api/system/models'),
  refreshModels: () => req('/api/system/models/refresh', { method: 'POST' }),
  loadModel: (id: string) => req(`/api/system/models/${encodeURIComponent(id)}/load`, { method: 'POST' }),
  settings: () => req<Record<string, string>>('/api/system/settings'),
  setSetting: (key: string, value: string) => req(`/api/system/settings/${key}`, { method: 'PUT', body: JSON.stringify({ value }) }),
  training: () => req<Record<string, unknown>>('/api/system/training'),
  miniTraining: () => req<Record<string, any>>('/api/system/training/mini'),
  learnStatus: () => req<Record<string, any>>('/api/system/training/learn-status'),
  learnFromChat: (steps = 80) => req<Record<string, any>>('/api/system/training/learn-from-chat', { method: 'POST', body: JSON.stringify({ steps }) }),
  exportDataset: () => req('/api/system/training/export', { method: 'POST' }),

  conversations: () => req<{ conversations: Conversation[] }>('/api/conversations'),
  conversation: (id: string) => req<Conversation>(`/api/conversations/${id}`),
  createConversation: (body: Record<string, unknown>) => req<Conversation>('/api/conversations', { method: 'POST', body: JSON.stringify(body) }),
  renameConversation: (id: string, title: string) => req<Conversation>(`/api/conversations/${id}`, { method: 'PATCH', body: JSON.stringify({ title }) }),
  deleteConversation: (id: string) => req(`/api/conversations/${id}`, { method: 'DELETE' }),

  upload: async (file: File): Promise<Attachment> => {
    const fd = new FormData()
    fd.append('file', file)
    const res = await fetch('/api/attachments', { method: 'POST', body: fd })
    if (!res.ok) throw new Error('Upload failed')
    return res.json()
  },

  projects: () => req<{ projects: Project[] }>('/api/projects'),
  project: (id: string) => req<Project>(`/api/projects/${id}`),
  createProject: (body: { name: string; description?: string; language?: string }) =>
    req<Project>('/api/projects', { method: 'POST', body: JSON.stringify(body) }),
  deleteProject: (id: string) => req(`/api/projects/${id}`, { method: 'DELETE' }),
  writeFile: (pid: string, path: string, content: string) =>
    req<ProjectFile>(`/api/projects/${pid}/files`, { method: 'PUT', body: JSON.stringify({ path, content }) }),
  deleteFile: (pid: string, path: string) =>
    req(`/api/projects/${pid}/files?path=${encodeURIComponent(path)}`, { method: 'DELETE' }),
  runCommand: (pid: string, command: string) =>
    req<{ ok: boolean; stdout: string; stderr: string; returncode: number; blocked?: boolean; reason?: string }>(
      `/api/projects/${pid}/run`, { method: 'POST', body: JSON.stringify({ command }) }
    ),

  memories: () => req<{ memories: Memory[] }>('/api/memories'),
  createMemory: (content: string, pinned = false) =>
    req<Memory>('/api/memories', { method: 'POST', body: JSON.stringify({ content, pinned }) }),
  updateMemory: (id: string, body: Record<string, unknown>) =>
    req<Memory>(`/api/memories/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteMemory: (id: string) => req(`/api/memories/${id}`, { method: 'DELETE' }),

  agentRuns: () => req<{ runs: AgentRun[] }>('/api/agent/runs'),
  createAgentRun: (body: Record<string, unknown>) => req<AgentRun>('/api/agent/runs', { method: 'POST', body: JSON.stringify(body) }),
  executeAgentRun: (id: string) => req<AgentRun>(`/api/agent/runs/${id}/execute`, { method: 'POST' }),
  agentDecision: (runId: string, stepId: string, decision: 'approve' | 'deny') =>
    req<AgentRun>(`/api/agent/runs/${runId}/steps/${stepId}/decision`, { method: 'POST', body: JSON.stringify({ decision }) }),

  evalRuns: () => req<{ runs: EvalRun[] }>('/api/evaluation/runs'),
  runEval: (suite: string, modelId?: string) =>
    req<EvalRun>('/api/evaluation/run', { method: 'POST', body: JSON.stringify({ suite, model_id: modelId }) }),
}

export interface StreamEvent {
  type: 'meta' | 'token' | 'done' | 'error'
  data: Record<string, any>
}

export async function streamChat(
  body: Record<string, unknown>,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  if (!res.ok || !res.body) {
    let detail = `HTTP ${res.status}`
    try { detail = (await res.json()).detail || detail } catch { /* ignore */ }
    throw new Error(detail)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const frames = buffer.split('\n\n')
    buffer = frames.pop() || ''
    for (const frame of frames) {
      const line = frame.split('\n').find((l) => l.startsWith('data:'))
      if (!line) continue
      try {
        onEvent(JSON.parse(line.slice(5).trim()) as StreamEvent)
      } catch { /* ignore malformed frame */ }
    }
  }
}
