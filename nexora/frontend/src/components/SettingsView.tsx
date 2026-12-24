import { useEffect, useState } from 'react'
import { Cpu, HardDrive, Download, Pin, Trash2, Plus, Brain, RefreshCw, Check, Sparkles } from 'lucide-react'
import { api } from '../api'
import type { HardwareProfile, Memory, ModelInfo } from '../types'

interface Props {
  hardware: HardwareProfile | null
  models: ModelInfo[]
  selectedModel: string
  onSelectModel: (id: string) => void
  onRefreshModels: () => void
  onNotify: (m: string, err?: boolean) => void
}

export function SettingsView({ hardware, models, selectedModel, onSelectModel, onRefreshModels, onNotify }: Props) {
  const [settings, setSettings] = useState<Record<string, string>>({})
  const [memories, setMemories] = useState<Memory[]>([])
  const [newMemory, setNewMemory] = useState('')
  const [training, setTraining] = useState<Record<string, any> | null>(null)
  const [mini, setMini] = useState<Record<string, any> | null>(null)
  const [learn, setLearn] = useState<Record<string, any>>({ status: 'idle' })
  const [tab, setTab] = useState<'models' | 'memory' | 'system'>('models')

  const refresh = async () => {
    try {
      const [s, m, t, mn, ls] = await Promise.all([api.settings(), api.memories(), api.training(), api.miniTraining(), api.learnStatus()])
      setSettings(s); setMemories(m.memories); setTraining(t); setMini(mn); setLearn(ls)
    } catch (e: any) { onNotify(e.message, true) }
  }
  useEffect(() => { refresh() }, [])
  useEffect(() => {
    if (learn.status !== 'running') return
    const id = setInterval(() => api.learnStatus().then((d) => { setLearn(d); if (d.status !== 'running') { refresh(); onNotify(d.status === 'completed' ? 'Chat learning complete — check measured loss' : 'Training failed') } }).catch(() => {}), 2500)
    return () => clearInterval(id)
  }, [learn.status])

  const save = async (key: string, value: string) => {
    try { await api.setSetting(key, value); setSettings((p) => ({ ...p, [key]: value })); onNotify('Preference saved') }
    catch (e: any) { onNotify(e.message, true) }
  }

  const addMemory = async () => {
    if (!newMemory.trim()) return
    try { await api.createMemory(newMemory.trim()); setNewMemory(''); await refresh(); onNotify('Memory added') }
    catch (e: any) { onNotify(e.message, true) }
  }

  return (
    <div className="mx-auto h-full max-w-4xl overflow-y-auto px-6 py-8 animate-fade-up">
      <h1 className="text-2xl font-semibold tracking-tight text-white">Settings</h1>
      <p className="mt-1 text-xs text-muted">Hardware-aware model configuration, user-controlled memory and progressive learning infrastructure.</p>

      <div className="mt-6 flex gap-1 border-b border-border">
        {([['models', 'Models & Hardware'], ['memory', 'Memory'], ['system', 'System & Learning']] as const).map(([id, label]) => (
          <button key={id} onClick={() => setTab(id)} className={`border-b-2 px-4 py-2.5 text-xs font-medium transition ${tab === id ? 'border-accent text-white' : 'border-transparent text-muted hover:text-slate-200'}`}>{label}</button>
        ))}
      </div>

      {tab === 'models' && (
        <div className="mt-6 space-y-5">
          {hardware && (
            <div className="rounded-2xl border border-border bg-[#111521] p-5">
              <div className="flex items-center gap-2 text-sm font-semibold text-white"><Cpu size={16} className="text-accent2" /> Detected Hardware</div>
              <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  ['CPU', `${hardware.cpu_count} cores`],
                  ['RAM', `${hardware.ram_total_gb.toFixed(1)} GB`],
                  ['GPU', hardware.gpu_name || 'None (CPU only)'],
                  ['Tier', hardware.tier],
                ].map(([k, v]) => (
                  <div key={k} className="rounded-xl border border-border bg-[#0c0f17] p-3">
                    <div className="text-[10px] uppercase tracking-wider text-muted">{k}</div>
                    <div className="mt-1 truncate text-xs font-semibold text-slate-100" title={v}>{v}</div>
                  </div>
                ))}
              </div>
              <div className="mt-3 text-[11px] text-muted">{hardware.cpu_name}</div>
            </div>
          )}

          <div className="flex items-center justify-between">
            <div className="text-sm font-semibold text-white">Model Catalog</div>
            <button onClick={() => { onRefreshModels(); refresh() }} className="flex items-center gap-1.5 rounded-lg border border-border px-2.5 py-1.5 text-[11px] text-muted hover:text-white"><RefreshCw size={12} /> Rescan</button>
          </div>
          <div className="space-y-2.5">
            {models.map((m) => (
              <div key={m.id} className={`rounded-xl border p-4 ${m.id === selectedModel ? 'border-accent/50 bg-accent/[0.07]' : 'border-border bg-[#111521]'}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Sparkles size={14} className={m.available ? 'text-accent' : 'text-muted'} />
                    <span className="text-xs font-semibold text-white">{m.name}</span>
                    {m.recommended && <span className="rounded bg-accent2/15 px-1.5 py-0.5 text-[9px] uppercase text-accent2">Recommended for your hardware</span>}
                  </div>
                  {m.available ? (
                    <button onClick={() => { onSelectModel(m.id); save('default_model', m.id) }} className={`flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-medium ${m.id === selectedModel ? 'bg-emerald-500/15 text-emerald-300' : 'border border-border text-slate-200 hover:border-accent/50'}`}>
                      {m.id === selectedModel && <Check size={12} />} {m.id === selectedModel ? 'Active' : 'Use model'}
                    </button>
                  ) : (
                    <span className="rounded-lg border border-border px-2 py-1 text-[10px] text-muted">Not installed</span>
                  )}
                </div>
                <p className="mt-2 text-[11px] leading-relaxed text-muted">{m.description}</p>
                {m.download_hint && <div className="mt-2 flex items-start gap-1.5 rounded-lg bg-obsidian/60 px-2.5 py-2 text-[10px] text-accent2"><Download size={12} className="mt-0.5 shrink-0" /> <span>{m.download_hint}</span></div>}
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'memory' && (
        <div className="mt-6 space-y-4">
          <div className="rounded-xl border border-border bg-[#111521] p-4">
            <div className="text-xs font-semibold text-white">User-controlled context</div>
            <p className="mt-1 text-[11px] text-muted">Pinned memories are injected into prompts. Retrieval separately indexes project files and memories using local BM25. Neither trains neural weights.</p>
            <div className="mt-3 flex gap-2">
              <input value={newMemory} onChange={(e) => setNewMemory(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && addMemory()} placeholder="e.g. I prefer concise TypeScript examples" className="flex-1 rounded-lg border border-border bg-obsidian px-3 py-2 text-xs text-white focus:border-accent focus:outline-none" />
              <button onClick={addMemory} className="flex items-center gap-1 rounded-lg bg-accent/25 px-3 py-2 text-xs font-medium text-accent"><Plus size={13} /> Add</button>
            </div>
          </div>
          <div className="space-y-2">
            {memories.map((m) => (
              <div key={m.id} className="flex items-center justify-between gap-3 rounded-xl border border-border bg-[#111521] px-4 py-3">
                <span className="text-xs text-slate-200">{m.content}</span>
                <div className="flex shrink-0 items-center gap-1.5">
                  <button title={m.pinned ? 'Unpin' : 'Pin'} onClick={async () => { await api.updateMemory(m.id, { pinned: !m.pinned }); refresh() }} className={`rounded p-1.5 ${m.pinned ? 'text-accent' : 'text-muted hover:text-white'}`}><Pin size={13} /></button>
                  <button title="Delete" onClick={async () => { await api.deleteMemory(m.id); refresh() }} className="rounded p-1.5 text-muted hover:text-rose-400"><Trash2 size={13} /></button>
                </div>
              </div>
            ))}
            {memories.length === 0 && <div className="text-xs text-muted/60">No saved memories.</div>}
          </div>
        </div>
      )}

      {tab === 'system' && (
        <div className="mt-6 space-y-5">
          <div className="rounded-2xl border border-border bg-[#111521] p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-white"><Brain size={16} className="text-accent" /> Progressive Learning Infrastructure</div>
            <p className="mt-2 text-[11px] leading-relaxed text-muted">{training?.phase || 'Loading…'}</p>
            <div className="mt-3 rounded-lg border border-border bg-obsidian p-3 text-[11px] text-slate-300">{training?.policy}</div>
            <div className="mt-3 flex items-center gap-2 text-[11px] text-muted">
              <HardDrive size={13} /> Prerequisites ready: <span className={training?.prerequisites?.ready_for_lora ? 'text-emerald-400' : 'text-amber-300'}>{String(training?.prerequisites?.ready_for_lora ?? false)}</span>
            </div>
            <button onClick={() => api.exportDataset().then((r: any) => onNotify(`Exported ${r.examples} examples to ${r.path}`)).catch((e) => onNotify(e.message, true))} className="mt-4 rounded-lg border border-accent/40 bg-accent/10 px-3 py-2 text-xs font-medium text-accent hover:bg-accent/20">Export chat dataset (JSONL)</button>
          </div>

          <div className="rounded-2xl border border-border bg-[#111521] p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-white"><Sparkles size={15} className="text-accent2" /> NEXORA Mini · Trained From Scratch</div>
            {mini?.trained ? (
              <>
                <p className="mt-2 text-[11px] leading-relaxed text-muted">
                  A {mini.params.toLocaleString()}-parameter transformer initialized from random weights and trained on {mini.examples.toLocaleString()} self-authored examples ({mini.tokens.toLocaleString()} tokens) in {mini.elapsed_seconds}s on CPU. No pretrained weights were used.
                </p>
                <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {[
                    ['Holdout loss', `${mini.initial_holdout_loss.toFixed(2)} → ${mini.final_holdout_loss.toFixed(2)}`],
                    ['Perplexity', `${mini.initial_perplexity.toFixed(0)} → ${mini.final_perplexity.toFixed(2)}`],
                    ['Steps', String(mini.curve?.length ? mini.curve[mini.curve.length - 1].step : 0)],
                    ['Train time', `${mini.elapsed_seconds}s`],
                  ].map(([k, v]) => (
                    <div key={k} className="rounded-lg border border-border bg-obsidian p-2.5">
                      <div className="text-[10px] uppercase tracking-wider text-muted">{k}</div>
                      <div className="mt-1 text-xs font-semibold text-slate-100">{v}</div>
                    </div>
                  ))}
                </div>
                {mini.resumed && mini.previous_holdout_loss != null && (
                  <p className="mt-2 text-[10px] text-accent2">
                    From-scratch checkpoint before chat continuation had holdout loss {mini.previous_holdout_loss.toFixed(3)}; the higher starting loss above reflects your real chat being out-of-distribution.
                  </p>
                )}
                <p className="mt-2 text-[10px] text-muted/80">Note: the corpus contains benchmark-style templates, so evaluation scores reflect in-distribution format learning, not general intelligence. Select "NEXORA Mini" in the model switcher to chat with it.</p>
                <div className="mt-4 rounded-xl border border-accent/25 bg-accent/[0.06] p-3.5">
                  <div className="text-xs font-semibold text-white">Learn from my chats</div>
                  <p className="mt-1 text-[11px] text-muted">Exports your real conversations into lessons and continues training NEXORA Mini on top of its current weights. Measured holdout loss is reported before/after — no claimed improvement without measurement.</p>
                  <button
                    disabled={learn.status === 'running'}
                    onClick={() => api.learnFromChat(80).then((r) => { setLearn({ status: r.started ? 'running' : 'failed', ...r }); onNotify(r.started ? 'Started learning from your chats…' : r.reason, !r.started) }).catch((e) => onNotify(e.message, true))}
                    className="mt-3 rounded-lg bg-accent/25 px-3 py-2 text-xs font-medium text-accent hover:bg-accent/35 disabled:opacity-50"
                  >
                    {learn.status === 'running' ? 'Training in progress…' : 'Continue training on my chats'}
                  </button>
                  {learn.status === 'completed' && (
                    <div className="mt-2 text-[11px] text-emerald-300">
                      Loss: {learn.previous_holdout_loss?.toFixed(3) ?? '?'} → {learn.holdout_loss_final?.toFixed(3) ?? '?'} ({learn.conversations} conversations)
                    </div>
                  )}
                  {learn.status === 'failed' && <div className="mt-2 text-[11px] text-rose-300">{learn.reason || learn.error}</div>}
                </div>
              </>
            ) : (
              <p className="mt-2 text-[11px] text-muted">Not trained yet. Train from random weights: <code className="text-accent2">python nexora/backend/app/training/train_cli.py</code></p>
            )}
          </div>
          <div className="rounded-2xl border border-border bg-[#111521] p-5">
            <div className="text-sm font-semibold text-white">Preferences</div>
            <div className="mt-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-300">Display name</span>
                <input value={settings.username || ''} onChange={(e) => setSettings((p) => ({ ...p, username: e.target.value }))} onBlur={() => save('username', settings.username || '')} placeholder="Your name" className="w-44 rounded-lg border border-border bg-obsidian px-3 py-1.5 text-xs text-white focus:outline-none" />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-300">Use pinned memories in prompts</span>
                <select value={settings.use_memory || 'true'} onChange={(e) => save('use_memory', e.target.value)} className="rounded-lg border border-border bg-obsidian px-3 py-1.5 text-xs text-white focus:outline-none"><option value="true">On</option><option value="false">Off</option></select>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-300">Use local BM25 retrieval</span>
                <select value={settings.use_retrieval || 'true'} onChange={(e) => save('use_retrieval', e.target.value)} className="rounded-lg border border-border bg-obsidian px-3 py-1.5 text-xs text-white focus:outline-none"><option value="true">On</option><option value="false">Off</option></select>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
