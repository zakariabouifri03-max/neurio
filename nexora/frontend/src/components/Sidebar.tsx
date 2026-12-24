import { useState } from 'react'
import {
  Bot, Code2, Cpu, FolderKanban, MessageSquare, Plus, Search, Settings,
  Sparkles, Trash2, Pencil, Check, X, FlaskConical, PanelLeftClose,
} from 'lucide-react'
import type { Conversation, View } from '../types'

const NAV: { id: View; label: string; icon: typeof Code2 }[] = [
  { id: 'coding', label: 'AI Coding', icon: Code2 },
  { id: 'projects', label: 'Projects', icon: FolderKanban },
  { id: 'agent', label: 'Agent Workspace', icon: Bot },
  { id: 'evaluations', label: 'Evaluations', icon: FlaskConical },
]

interface Props {
  view: View
  setView: (v: View) => void
  conversations: Conversation[]
  activeConvId: string | null
  onSelectConv: (id: string) => void
  onNewChat: () => void
  onDeleteConv: (id: string) => void
  onRenameConv: (id: string, title: string) => void
  onClose?: () => void
}

export function Sidebar({ view, setView, conversations, activeConvId, onSelectConv, onNewChat, onDeleteConv, onRenameConv, onClose }: Props) {
  const [search, setSearch] = useState('')
  const [editing, setEditing] = useState<string | null>(null)
  const [draft, setDraft] = useState('')
  const filtered = conversations.filter((c) => c.title.toLowerCase().includes(search.toLowerCase()))

  return (
    <aside className="flex h-full w-[268px] shrink-0 flex-col border-r border-border bg-[#0c0f17]/95 backdrop-blur-xl">
      {/* Brand */}
      <div className="flex items-center justify-between px-4 pt-5 pb-4">
        <div className="flex items-center gap-2.5">
          <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#8b7bff] via-[#6b5cf0] to-[#38bdf8] shadow-glow">
            <Sparkles size={18} className="text-white" />
          </div>
          <div>
            <div className="text-[15px] font-bold tracking-tight text-white">NEXORA <span className="text-accent">AI</span></div>
            <div className="text-[10px] tracking-wide text-muted">YOUR INTELLIGENCE</div>
          </div>
        </div>
        {onClose && <button onClick={onClose} className="rounded-lg p-1.5 text-muted hover:bg-white/5 hover:text-white"><PanelLeftClose size={16} /></button>}
      </div>

      {/* New chat */}
      <div className="px-3">
        <button
          onClick={() => { onNewChat(); setView('chat'); onClose?.() }}
          className="flex w-full items-center justify-center gap-2 rounded-xl border border-accent/30 bg-gradient-to-r from-accent/20 to-accent2/10 px-3 py-2.5 text-sm font-medium text-white transition hover:border-accent/60 hover:from-accent/30"
        >
          <Plus size={16} /> New Chat
        </button>
      </div>

      {/* Search */}
      <div className="px-3 pt-3">
        <div className="flex items-center gap-2 rounded-lg border border-border bg-[#111521] px-2.5 py-2">
          <Search size={14} className="text-muted" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search conversations"
            className="w-full bg-transparent text-xs text-slate-200 placeholder:text-muted/70 focus:outline-none"
          />
        </div>
      </div>

      {/* Workspace nav */}
      <nav className="mt-4 space-y-0.5 px-3">
        {NAV.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => { setView(id); onClose?.() }}
            className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium transition ${
              view === id ? 'bg-white/[0.08] text-white' : 'text-muted hover:bg-white/[0.04] hover:text-slate-200'
            }`}
          >
            <Icon size={16} className={view === id ? 'text-accent' : ''} />
            {label}
          </button>
        ))}
      </nav>

      {/* History */}
      <div className="mt-5 flex min-h-0 flex-1 flex-col">
        <div className="px-4 pb-2 text-[10px] font-semibold uppercase tracking-widest text-muted/70">Chat History</div>
        <div className="min-h-0 flex-1 space-y-0.5 overflow-y-auto px-2 pb-3">
          {filtered.length === 0 && <div className="px-3 py-4 text-xs text-muted/60">No conversations yet</div>}
          {filtered.map((c) => (
            <div
              key={c.id}
              className={`group flex items-center gap-1 rounded-lg px-2 py-2 transition ${
                view === 'chat' && activeConvId === c.id ? 'bg-white/[0.08]' : 'hover:bg-white/[0.04]'
              }`}
            >
              <button
                onClick={() => { onSelectConv(c.id); setView('chat'); onClose?.() }}
                className="flex min-w-0 flex-1 items-center gap-2 text-left"
              >
                <MessageSquare size={14} className="shrink-0 text-muted" />
                {editing === c.id ? (
                  <input
                    autoFocus
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') { onRenameConv(c.id, draft); setEditing(null) }
                      if (e.key === 'Escape') setEditing(null)
                    }}
                    onClick={(e) => e.stopPropagation()}
                    className="w-full rounded bg-obsidian px-1.5 py-0.5 text-xs text-white outline-none ring-1 ring-accent"
                  />
                ) : (
                  <span className="truncate text-xs text-slate-300">{c.title}</span>
                )}
              </button>
              {editing === c.id ? (
                <>
                  <button onClick={() => { onRenameConv(c.id, draft); setEditing(null) }} className="p-1 text-emerald-400"><Check size={12} /></button>
                  <button onClick={() => setEditing(null)} className="p-1 text-muted"><X size={12} /></button>
                </>
              ) : (
                <div className="hidden items-center group-hover:flex">
                  <button
                    title="Rename"
                    onClick={() => { setEditing(c.id); setDraft(c.title) }}
                    className="rounded p-1 text-muted hover:text-white"
                  ><Pencil size={12} /></button>
                  <button
                    title="Delete"
                    onClick={() => onDeleteConv(c.id)}
                    className="rounded p-1 text-muted hover:text-rose-400"
                  ><Trash2 size={12} /></button>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Footer */}
      <div className="border-t border-border p-3">
        <button
          onClick={() => { setView('settings'); onClose?.() }}
          className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium transition ${
            view === 'settings' ? 'bg-white/[0.08] text-white' : 'text-muted hover:bg-white/[0.04] hover:text-slate-200'
          }`}
        >
          <Settings size={16} /> Settings
        </button>
        <div className="mt-2 flex items-center gap-2 px-3 text-[10px] text-muted/70">
          <Cpu size={12} /> Local-first · Zero paid APIs
        </div>
      </div>
    </aside>
  )
}
