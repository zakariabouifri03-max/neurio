import { useEffect, useState } from 'react'
import {
  Bot, CheckCircle2, XCircle, Clock, ShieldAlert, Play, Loader2,
  FileCode2, Terminal, Search, ClipboardCheck, ChevronRight,
} from 'lucide-react'
import { api } from '../api'
import type { AgentRun, Project } from '../types'

const STATUS_STYLE: Record<string, string> = {
  done: 'text-emerald-400',
  failed: 'text-rose-400',
  blocked: 'text-amber-400',
  skipped: 'text-muted',
  running: 'text-accent2',
  pending: 'text-muted',
}

function KindIcon({ kind }: { kind: string }) {
  const Icon = kind === 'write_file' ? FileCode2 : kind === 'run_command' ? Terminal : kind === 'verify' ? ClipboardCheck : Search
  return <Icon size={14} className="text-accent2" />
}

export function AgentWorkspace({ projects, selectedModel, onNotify }: { projects: Project[]; selectedModel: string; onNotify: (m: string, err?: boolean) => void }) {
  const [objective, setObjective] = useState('')
  const [projectId, setProjectId] = useState('')
  const [runs, setRuns] = useState<AgentRun[]>([])
  const [activeId, setActiveId] = useState<string>('')
  const [busy, setBusy] = useState(false)
  const run = runs.find((r) => r.id === activeId) || runs[0] || null

  const refresh = async () => {
    try { const data = await api.agentRuns(); setRuns(data.runs); if (!activeId && data.runs[0]) setActiveId(data.runs[0].id) }
    catch (e: any) { onNotify(e.message, true) }
  }
  useEffect(() => { refresh() }, [])

  const create = async () => {
    if (!objective.trim()) return
    setBusy(true)
    try {
      const created = await api.createAgentRun({ objective: objective.trim(), project_id: projectId || null, model_id: selectedModel })
      setActiveId(created.id)
      await refresh()
      if (created.status === 'failed') onNotify(created.result || 'Planning failed', true)
    } catch (e: any) { onNotify(e.message, true) } finally { setBusy(false) }
  }

  const execute = async () => {
    if (!run) return
    setBusy(true)
    try { await api.executeAgentRun(run.id); await refresh() } catch (e: any) { onNotify(e.message, true) } finally { setBusy(false) }
  }

  const decide = async (stepId: string, decision: 'approve' | 'deny') => {
    if (!run) return
    try { await api.agentDecision(run.id, stepId, decision); await refresh() } catch (e: any) { onNotify(e.message, true) }
  }

  return (
    <div className="mx-auto flex h-full max-w-5xl gap-6 px-6 py-7">
      {/* Left: objective + history */}
      <div className="flex w-[340px] shrink-0 flex-col gap-4">
        <div className="rounded-2xl border border-border bg-[#111521] p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-white"><Bot size={16} className="text-accent" /> Autonomous Agent</div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-muted">
            Plans tasks with the real model, writes files, runs allowlisted commands and verifies results. Destructive steps require your approval.
          </p>
          <textarea
            value={objective} onChange={(e) => setObjective(e.target.value)} rows={4}
            placeholder="e.g. Create a Python script that computes prime numbers and a test file, then verify it compiles."
            className="mt-3 w-full resize-none rounded-xl border border-border bg-obsidian p-3 text-xs leading-relaxed text-slate-100 placeholder:text-muted/60 focus:border-accent/60 focus:outline-none"
          />
          <select value={projectId} onChange={(e) => setProjectId(e.target.value)} className="mt-2 w-full rounded-lg border border-border bg-obsidian px-2.5 py-2 text-xs text-slate-200 focus:outline-none">
            <option value="">Sandbox workspace (default)</option>
            {projects.map((p) => <option key={p.id} value={p.id}>Project: {p.name}</option>)}
          </select>
          <button onClick={create} disabled={busy || !objective.trim()} className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-accent to-[#5a4cd8] py-2.5 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-40">
            {busy ? <Loader2 size={14} className="animate-spin" /> : <ChevronRight size={14} />} Create Implementation Plan
          </button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto rounded-2xl border border-border bg-[#111521] p-3">
          <div className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted">Run History</div>
          {runs.length === 0 && <div className="text-xs text-muted/60">No runs yet.</div>}
          {runs.map((r) => (
            <button key={r.id} onClick={() => setActiveId(r.id)} className={`mb-1.5 w-full rounded-lg px-2.5 py-2 text-left text-xs transition ${run?.id === r.id ? 'bg-accent/15 text-white' : 'text-slate-300 hover:bg-white/5'}`}>
              <div className="truncate">{r.objective}</div>
              <div className="mt-1 text-[10px] uppercase tracking-wide text-muted">{r.status}</div>
            </button>
          ))}
        </div>
      </div>

      {/* Right: plan & steps */}
      <div className="min-h-0 flex-1 overflow-y-auto rounded-2xl border border-border bg-[#111521] p-5">
        {!run ? (
          <div className="flex h-full flex-col items-center justify-center gap-3 text-muted">
            <Bot size={34} className="opacity-40" />
            <p className="text-xs">Describe an objective to generate an executable plan.</p>
          </div>
        ) : (
          <div className="animate-fade-up">
            <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border pb-4">
              <div>
                <h2 className="text-sm font-semibold text-white">{run.objective}</h2>
                <div className="mt-1 text-[11px] text-muted">Model: {run.model_id} · Status: <span className="font-medium text-slate-200">{run.status}</span></div>
              </div>
              {(run.status === 'planned' || run.status === 'awaiting_approval' || run.status === 'failed') && (
                <button onClick={execute} disabled={busy} className="flex items-center gap-1.5 rounded-lg bg-emerald-500/15 px-3 py-1.5 text-xs font-medium text-emerald-300 hover:bg-emerald-500/25 disabled:opacity-40">
                  {busy ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />}
                  {run.status === 'planned' ? 'Execute Plan' : 'Continue'}
                </button>
              )}
            </div>

            <div className="mt-4 space-y-2.5">
              {run.steps.map((s) => (
                <div key={s.id} className="rounded-xl border border-border bg-[#0d111b] p-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <KindIcon kind={s.kind} />
                      <span className="text-xs font-semibold text-slate-100">#{s.step_index + 1} {s.title}</span>
                      <span className="rounded bg-white/5 px-1.5 py-0.5 font-mono text-[10px] text-muted">{s.kind}</span>
                    </div>
                    <span className={`flex items-center gap-1 text-[10px] font-semibold uppercase ${STATUS_STYLE[s.status] || 'text-muted'}`}>
                      {s.status === 'done' ? <CheckCircle2 size={12} /> : s.status === 'failed' ? <XCircle size={12} /> : <Clock size={12} />}
                      {s.status}
                    </span>
                  </div>
                  <div className="mt-2 font-mono text-[11px] text-muted">{s.detail.slice(0, 400)}</div>
                  {s.requires_approval && s.approval_status === 'not_required' && (
                    <div className="mt-3 flex items-center justify-between rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2">
                      <span className="flex items-center gap-1.5 text-[11px] text-amber-200"><ShieldAlert size={13} /> Approval required for this step</span>
                      <div className="flex gap-1.5">
                        <button onClick={() => decide(s.id, 'approve')} className="rounded bg-emerald-500/20 px-2 py-1 text-[11px] text-emerald-300 hover:bg-emerald-500/30">Approve</button>
                        <button onClick={() => decide(s.id, 'deny')} className="rounded bg-rose-500/20 px-2 py-1 text-[11px] text-rose-300 hover:bg-rose-500/30">Deny</button>
                      </div>
                    </div>
                  )}
                  {s.approval_status !== 'not_required' && (
                    <div className="mt-2 text-[10px] text-muted">Decision: <span className="text-slate-300">{s.approval_status}</span></div>
                  )}
                </div>
              ))}
            </div>

            {run.result && (
              <div className="mt-5 rounded-xl border border-border bg-[#0b0e16] p-4">
                <div className="text-[10px] font-semibold uppercase tracking-wider text-muted">Agent Report</div>
                <pre className="mt-2 whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-200">{run.result}</pre>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
