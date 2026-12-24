import { useEffect, useRef, useState } from 'react'
import { ChevronDown, Cpu, Menu, Settings, Sparkles, User, Zap, Check } from 'lucide-react'
import type { HardwareProfile, ModelInfo, View } from '../types'

interface Props {
  title: string
  models: ModelInfo[]
  selectedModel: string
  onSelectModel: (id: string) => void
  hardware: HardwareProfile | null
  view: View
  onOpenMenu: () => void
  onOpenSettings: () => void
}

export function TopBar({ title, models, selectedModel, onSelectModel, hardware, onOpenMenu, onOpenSettings }: Props) {
  const [open, setOpen] = useState(false)
  const [account, setAccount] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const current = models.find((m) => m.id === selectedModel)
  useEffect(() => {
    const close = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  return (
    <header className="z-20 flex h-14 shrink-0 items-center justify-between border-b border-border bg-[#0b0e16]/80 px-4 backdrop-blur-xl">
      <div className="flex items-center gap-3">
        <button onClick={onOpenMenu} className="rounded-lg p-1.5 text-muted hover:bg-white/5 hover:text-white lg:hidden"><Menu size={18} /></button>
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-100">
          <Sparkles size={15} className="text-accent" />
          <span>{title}</span>
        </div>
      </div>

      <div className="flex items-center gap-2.5" ref={ref}>
        {hardware && (
          <div className="hidden items-center gap-1.5 rounded-full border border-border bg-[#121724] px-2.5 py-1 text-[11px] text-muted md:flex" title={`${hardware.cpu_count} CPU · ${hardware.ram_total_gb} GB RAM${hardware.gpu_name ? ` · ${hardware.gpu_name}` : ''}`}>
            <Cpu size={12} className="text-accent2" />
            <span className="capitalize">{hardware.tier}</span>
            <span className="text-border">·</span>
            <span>{hardware.ram_total_gb.toFixed(1)} GB</span>
          </div>
        )}

        {/* Model selector */}
        <div className="relative">
          <button
            onClick={() => setOpen((v) => !v)}
            className="flex items-center gap-2 rounded-lg border border-border bg-[#141926] px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-accent/50"
          >
            <Zap size={13} className="text-accent" />
            <span className="max-w-[180px] truncate">{current?.name || 'Select model'}</span>
            <ChevronDown size={13} className="text-muted" />
          </button>
          {open && (
            <div className="absolute right-0 top-11 z-50 w-[360px] animate-fade-up overflow-hidden rounded-xl border border-border bg-[#111623] shadow-2xl">
              <div className="border-b border-border px-4 py-3">
                <div className="text-xs font-semibold text-white">Model Engine</div>
                <div className="mt-0.5 text-[11px] text-muted">Real local models · no simulated intelligence</div>
              </div>
              <div className="max-h-[380px] overflow-y-auto p-1.5">
                {models.map((m) => (
                  <button
                    key={m.id}
                    onClick={() => { if (m.available) { onSelectModel(m.id); setOpen(false) } else onOpenSettings() }}
                    className={`flex w-full flex-col gap-1 rounded-lg px-3 py-2.5 text-left transition ${
                      m.id === selectedModel ? 'bg-accent/15' : 'hover:bg-white/[0.05]'
                    } ${!m.available ? 'opacity-65' : ''}`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-xs font-medium text-slate-100">{m.name}</span>
                      <div className="flex shrink-0 items-center gap-1">
                        {m.recommended && <span className="rounded bg-accent2/15 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-accent2">Recommended</span>}
                        {m.available ? <Check size={13} className="text-emerald-400" /> : <span className="text-[10px] text-muted">Install</span>}
                      </div>
                    </div>
                    <div className="text-[11px] text-muted">{m.description}</div>
                    <div className="flex items-center gap-2 text-[10px] text-muted/80">
                      <span>{m.provider}</span>{m.quant && <>· {m.quant}</>}{m.approx_ram_gb > 0 && <>· ~{m.approx_ram_gb} GB</>}
                    </div>
                  </button>
                ))}
              </div>
              <button onClick={() => { onOpenSettings(); setOpen(false) }} className="w-full border-t border-border px-4 py-2.5 text-left text-[11px] font-medium text-accent2 hover:bg-white/5">
                Manage installed models & setup →
              </button>
            </div>
          )}
        </div>

        <button onClick={onOpenSettings} title="Settings" className="rounded-lg p-1.5 text-muted hover:bg-white/5 hover:text-white"><Settings size={16} /></button>
        <div className="relative">
          <button onClick={() => setAccount((v) => !v)} className="flex h-8 w-8 items-center justify-center rounded-full border border-accent/40 bg-gradient-to-br from-accent/40 to-accent2/30 text-white">
            <User size={15} />
          </button>
          {account && (
            <div className="absolute right-0 top-10 z-50 w-52 animate-fade-up rounded-xl border border-border bg-[#111623] p-2 shadow-2xl">
              <div className="px-2 py-1.5 text-[11px] text-muted">Local workspace · private by default</div>
              <button onClick={() => { onOpenSettings(); setAccount(false) }} className="w-full rounded-lg px-2 py-1.5 text-left text-xs text-slate-200 hover:bg-white/5">Preferences</button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
