export type View = 'chat' | 'coding' | 'projects' | 'agent' | 'evaluations' | 'settings'
export type Mode = 'chat' | 'coding' | 'agent'

export interface Message {
  id: string
  conversation_id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  model_id?: string | null
  tokens?: number
  latency_ms?: number
  meta?: Record<string, unknown>
  created_at: number
}

export interface Conversation {
  id: string
  title: string
  mode: Mode
  model_id: string | null
  project_id: string | null
  created_at: number
  updated_at: number
  messages?: Message[]
}

export interface ModelInfo {
  id: string
  name: string
  provider: string
  quant: string
  approx_ram_gb: number
  available: boolean
  is_default: boolean
  recommended: boolean
  description: string
  path: string | null
  capabilities: string[]
  reason: string | null
  download_hint: string | null
}

export interface HardwareProfile {
  cpu_count: number
  cpu_name: string
  ram_total_gb: number
  ram_available_gb: number
  gpu_name: string | null
  gpu_vram_gb: number | null
  os_name: string
  tier: string
  recommended_models: string[]
}

export interface Project {
  id: string
  name: string
  description: string
  language: string
  file_count?: number
  created_at: number
  updated_at: number
  files?: ProjectFile[]
}

export interface ProjectFile {
  id: string
  path: string
  content: string
  language: string
  updated_at: number
}

export interface Memory {
  id: string
  content: string
  source: string
  tags: string[]
  pinned: boolean
  created_at: number
}

export interface AgentStep {
  id: string
  run_id: string
  step_index: number
  title: string
  kind: string
  status: string
  detail: string
  requires_approval: boolean
  approval_status: string
}

export interface AgentRun {
  id: string
  objective: string
  project_id: string | null
  model_id: string | null
  status: string
  plan: unknown[]
  result: string
  steps: AgentStep[]
  created_at: number
  updated_at: number
}

export interface EvalCaseResult {
  id: string
  category: string
  passed: boolean
  detail: string
  latency_ms: number
  output_excerpt: string
}

export interface EvalRun {
  id: string
  suite: string
  model_id: string
  metrics: {
    score: number
    passed: number
    total: number
    avg_latency_ms: number
    avg_words_per_sec: number
  }
  cases: EvalCaseResult[]
  created_at: number
}

export interface Attachment {
  id: string
  filename: string
  size: number
  mime: string
}
