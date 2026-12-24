import { useEffect, useState } from 'react'
import { FlaskConical, Play, CheckCircle2, XCircle, Loader2, Clock, TrendingUp } from 'lucide-react'
import { api } from '../api'
import type { EvalRun } from '../types'

export function EvaluationsView({ selectedModel, onNotify }: { selectedModel: string; onNotify: (m: string, err?: boolean) => void }) {
  const [runs, setRuns] = useState<EvalRun[]>([])
  const [latest, setLatest] = useState<EvalRun | null>(null)
  const [suite, setSuite] = useState<'core' | 'coding' | 'all'>('all')
  const [busy, setBusy] = useState(false)

  const refresh = async () => {
    try { const d = await api.evalRuns(); setRuns(d.runs); if (d.runs[0]) setLatest(d.runs[0]) }
    catch (e: any) { onNotify(e.message, true) }
  }
  useEffect(() => { refresh() }, [])

  const run = async () => {
    setBusy(true)
    try { const r = await api.runEval(suite, selectedModel); setLatest(r); await refresh(); onNotify(`Evaluation complete: ${(r.metrics.score * 100).toFixed(0)}% pass rate`) }
    catch (e: any) { onNotify(e.message, true) } finally { setBusy(false) }
  }

  return (
    <div className="mx-auto h-full max-w-4xl overflow-y-auto px-6 py-8 animate-fade-up">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">Evaluations</h1>
          <p className="mt-1 text-xs text-muted">Measurable benchmarks for instruction following, reasoning, context retention, coding accuracy and speed.</p>
        </div>
        <div className="flex items-center gap-2">
          <select value={suite} onChange={(e) => setSuite(e.target.value as any)} className="rounded-lg border border-border bg-[#121724] px-3 py-2 text-xs text-white focus:outline-none">
            <option value="core">Core suite</option><option value="coding">Coding suite</option><option value="all">All suites</option>
          </select>
          <button onClick={run} disabled={busy} className="flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-accent to-[#5a4cd8] px-4 py-2 text-xs font-semibold text-white disabled:opacity-40">
            {busy ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />} Run Benchmark
          </button>
        </div>
      </div>

      {latest && (
        <div className="mt-7 space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              ['Pass rate', `${(latest.metrics.score * 100).toFixed(0)}%`, TrendingUp],
              ['Passed', `${latest.metrics.passed} / ${latest.metrics.total}`, CheckCircle2],
              ['Avg latency', `${(latest.metrics.avg_latency_ms / 1000).toFixed(2)}s`, Clock],
              ['Speed', `${latest.metrics.avg_words_per_sec} w/s`, FlaskConical],
            ].map(([label, value, Icon]) => (
              <div key={label as string} className="rounded-xl border border-border bg-[#111521] p-4">
                <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-muted"><Icon size={12} className="text-accent" /> {label as string}</div>
                <div className="mt-2 text-lg font-semibold text-white">{value as string}</div>
              </div>
            ))}
          </div>
          <div className="text-[11px] text-muted">Model: <span className="text-slate-200">{latest.model_id}</span> · Suite: {latest.suite}</div>
          <div className="space-y-2">
            {latest.cases.map((c) => (
              <div key={c.id} className="rounded-xl border border-border bg-[#111521] p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs font-semibold text-slate-100">
                    {c.passed ? <CheckCircle2 size={14} className="text-emerald-400" /> : <XCircle size={14} className="text-rose-400" />}
                    {c.category}
                  </div>
                  <span className="text-[11px] text-muted">{c.latency_ms} ms</span>
                </div>
                <div className="mt-1.5 text-[11px] text-muted">{c.detail}</div>
                <details className="mt-2">
                  <summary className="cursor-pointer text-[11px] text-accent2">View model output</summary>
                  <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap rounded-lg bg-obsidian p-3 font-mono text-[11px] text-slate-300">{c.output_excerpt}</pre>
                </details>
              </div>
            ))}
          </div>
        </div>
      )}
      {!latest && (
        <div className="mt-10 flex flex-col items-center gap-3 rounded-2xl border border-dashed border-border py-14 text-muted">
          <FlaskConical size={30} className="opacity-40" />
          <p className="text-xs">Run a benchmark to measure your current model's real performance.</p>
        </div>
      )}
      {runs.length > 1 && (
        <div className="mt-8">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-muted">History</h2>
          <div className="mt-3 space-y-1.5">
            {runs.slice(0, 10).map((r) => (
              <div key={r.id} className="flex items-center justify-between rounded-lg border border-border bg-[#0d111b] px-3 py-2 text-[11px] text-slate-300">
                <span>{r.model_id} · {r.suite}</span>
                <span className="font-mono text-accent2">{(r.metrics.score * 100).toFixed(0)}% · {(r.metrics.avg_latency_ms / 1000).toFixed(2)}s</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
