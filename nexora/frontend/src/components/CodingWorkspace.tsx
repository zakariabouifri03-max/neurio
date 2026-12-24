import { useEffect, useRef, useState } from 'react'
import {
  Code2, FileCode2, FilePlus2, FolderOpen, Play, Save, Terminal, Eye,
  Trash2, Sparkles, Send, Loader2, Plus, ChevronRight,
} from 'lucide-react'
import { api, streamChat } from '../api'
import { Markdown } from './Markdown'
import type { Project, ProjectFile } from '../types'

interface Props {
  projects: Project[]
  selectedModel: string
  initialProjectId?: string
  onRefreshProjects: () => void
  onNotify: (msg: string, error?: boolean) => void
}

export function CodingWorkspace({ projects, selectedModel, initialProjectId, onRefreshProjects, onNotify }: Props) {
  const [projectId, setProjectId] = useState<string>(initialProjectId || '')
  const [project, setProject] = useState<Project | null>(null)
  const [activeFile, setActiveFile] = useState<string>('')
  const [draft, setDraft] = useState('')
  const [newFile, setNewFile] = useState('')
  const [showNewFile, setShowNewFile] = useState(false)
  const [tab, setTab] = useState<'editor' | 'terminal' | 'preview'>('editor')
  const [command, setCommand] = useState('python3 -m compileall -q .')
  const [termLines, setTermLines] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const [dirty, setDirty] = useState(false)
  const [aiInput, setAiInput] = useState('')
  const [aiMessages, setAiMessages] = useState<{ role: string; content: string }[]>([])
  const [aiBusy, setAiBusy] = useState(false)
  const abortRef = useRef<AbortController | null>(null)

  useEffect(() => {
    if (initialProjectId && initialProjectId !== projectId) { setProjectId(initialProjectId); return }
    if (!projectId && projects.length > 0) setProjectId(projects[0].id)
    if (projectId && !projects.some((p) => p.id === projectId)) setProjectId(projects[0]?.id || '')
  }, [projects, projectId, initialProjectId])

  useEffect(() => {
    if (!projectId) { setProject(null); return }
    api.project(projectId).then((p) => {
      setProject(p)
      const first = p.files?.[0]
      if (first && !p.files?.some((f) => f.path === activeFile)) {
        setActiveFile(first.path)
        setDraft(first.content)
        setDirty(false)
      } else if (!first) {
        setActiveFile('')
        setDraft('')
      }
    }).catch((e) => onNotify(String(e), true))
  }, [projectId, projects])

  const selectFile = (f: ProjectFile) => {
    setActiveFile(f.path)
    setDraft(f.content)
    setDirty(false)
    setTab('editor')
  }

  const save = async () => {
    if (!projectId || !activeFile) return
    try {
      await api.writeFile(projectId, activeFile, draft)
      setDirty(false)
      onRefreshProjects()
      onNotify(`Saved ${activeFile}`)
      setProject(await api.project(projectId))
    } catch (e: any) { onNotify(e.message, true) }
  }

  const createFile = async () => {
    const path = newFile.trim().replace(/^\/+/, '')
    if (!projectId || !path) return
    try {
      await api.writeFile(projectId, path, '')
      setShowNewFile(false)
      setNewFile('')
      setActiveFile(path)
      setDraft('')
      setDirty(false)
      onRefreshProjects()
      setProject(await api.project(projectId))
      onNotify(`Created ${path}`)
    } catch (e: any) { onNotify(e.message, true) }
  }

  const removeFile = async (path: string) => {
    if (!projectId) return
    try {
      await api.deleteFile(projectId, path)
      if (activeFile === path) { setActiveFile(''); setDraft('') }
      setProject(await api.project(projectId))
      onRefreshProjects()
    } catch (e: any) { onNotify(e.message, true) }
  }

  const run = async () => {
    if (!projectId || !command.trim()) return
    setTab('terminal')
    setTermLines((p) => [...p, `$ ${command}`])
    setBusy(true)
    try {
      const r = await api.runCommand(projectId, command)
      if (r.blocked) setTermLines((p) => [...p, `⛔ ${r.reason || 'Blocked by sandbox'}`])
      else setTermLines((p) => [...p, r.stdout || '', r.stderr || '', `[exit ${r.returncode}]`])
    } catch (e: any) { setTermLines((p) => [...p, `Error: ${e.message}`]) } finally { setBusy(false) }
  }

  const askAI = async () => {
    const text = aiInput.trim()
    if (!text || aiBusy || !projectId) return
    setAiInput('')
    setAiMessages((p) => [...p, { role: 'user', content: text }, { role: 'assistant', content: '' }])
    setAiBusy(true)
    abortRef.current = new AbortController()
    try {
      await streamChat(
        { content: text, mode: 'coding', project_id: projectId, model_id: selectedModel },
        (ev) => {
          if (ev.type === 'token') {
            setAiMessages((p) => {
              const copy = [...p]
              copy[copy.length - 1] = { ...copy[copy.length - 1], content: copy[copy.length - 1].content + (ev.data.text || '') }
              return copy
            })
          } else if (ev.type === 'error') {
            setAiMessages((p) => {
              const copy = [...p]
              copy[copy.length - 1] = { role: 'assistant', content: `⚠️ ${ev.data.message}` }
              return copy
            })
          }
        },
        abortRef.current.signal,
      )
    } catch (e: any) { onNotify(e.message, true) } finally { setAiBusy(false) }
  }

  const htmlFile = project?.files?.find((f) => f.path.endsWith('.html'))
  const active = project?.files?.find((f) => f.path === activeFile)

  return (
    <div className="flex h-full min-h-0">
      {/* File explorer */}
      <div className="flex w-56 shrink-0 flex-col border-r border-border bg-[#0c0f17]">
        <div className="flex items-center justify-between border-b border-border px-3 py-2.5">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">Explorer</span>
          <button onClick={() => setShowNewFile((v) => !v)} title="New file" className="rounded p-1 text-muted hover:bg-white/5 hover:text-white"><FilePlus2 size={14} /></button>
        </div>
        <div className="p-2">
          <div className="flex items-center gap-1.5 rounded-lg border border-border bg-[#121724] px-2 py-1.5">
            <FolderOpen size={13} className="text-accent" />
            <select
              value={projectId}
              onChange={(e) => { setProjectId(e.target.value); setActiveFile(''); setTermLines([]) }}
              className="w-full bg-transparent text-xs text-slate-200 focus:outline-none"
            >
              {projects.length === 0 && <option value="">No projects</option>}
              {projects.map((p) => <option key={p.id} value={p.id} className="bg-[#121724]">{p.name}</option>)}
            </select>
          </div>
        </div>
        {showNewFile && (
          <div className="px-2 pb-2">
            <input
              autoFocus value={newFile} onChange={(e) => setNewFile(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') createFile(); if (e.key === 'Escape') setShowNewFile(false) }}
              placeholder="e.g. src/main.py"
              className="w-full rounded-lg border border-accent/50 bg-obsidian px-2 py-1.5 text-xs text-white focus:outline-none"
            />
          </div>
        )}
        <div className="min-h-0 flex-1 overflow-y-auto px-1.5">
          {project?.files?.map((f) => (
            <div key={f.id} className={`group flex items-center gap-1.5 rounded-md px-2 py-1.5 ${activeFile === f.path ? 'bg-accent/15 text-white' : 'text-slate-300 hover:bg-white/[0.04]'}`}>
              <button onClick={() => selectFile(f)} className="flex min-w-0 flex-1 items-center gap-1.5 text-left text-xs">
                <ChevronRight size={11} className="text-muted" />
                <FileCode2 size={13} className="shrink-0 text-accent2" />
                <span className="truncate font-mono">{f.path}</span>
              </button>
              <button onClick={() => removeFile(f.path)} className="hidden text-muted hover:text-rose-400 group-hover:block"><Trash2 size={12} /></button>
            </div>
          ))}
          {projects.length === 0 && (
            <div className="px-3 py-6 text-center text-xs text-muted">Create a project first in the Projects view.</div>
          )}
        </div>
        <div className="border-t border-border px-3 py-2 text-[10px] text-muted">Sandbox · workspace confined</div>
      </div>

      {/* Center: editor / terminal / preview */}
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex h-10 shrink-0 items-center justify-between border-b border-border bg-[#0f131d] px-3">
          <div className="flex items-center gap-1">
            {([['editor', Code2, 'Editor'], ['terminal', Terminal, 'Terminal'], ['preview', Eye, 'Preview']] as const).map(([id, Icon, label]) => (
              <button key={id} onClick={() => setTab(id)} className={`flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition ${tab === id ? 'bg-white/[0.08] text-white' : 'text-muted hover:text-slate-200'}`}>
                <Icon size={13} /> {label}
              </button>
            ))}
          </div>
          {tab === 'editor' && activeFile && (
            <button onClick={save} className="flex items-center gap-1.5 rounded-lg bg-accent/20 px-2.5 py-1 text-xs font-medium text-accent transition hover:bg-accent/30">
              <Save size={13} /> {dirty ? 'Save *' : 'Saved'}
            </button>
          )}
        </div>

        {tab === 'editor' && (
          <div className="flex min-h-0 flex-1 flex-col">
            {activeFile ? (
              <>
                <div className="flex items-center gap-2 border-b border-border/60 bg-[#0d111a] px-4 py-1.5 font-mono text-[11px] text-accent2">
                  <FileCode2 size={12} /> {activeFile} <span className="text-muted">· {active?.language}</span>
                </div>
                <div className="flex min-h-0 flex-1 overflow-auto bg-[#0a0d14] font-mono text-[13px]">
                  <div className="select-none border-r border-border/40 px-3 py-3 text-right text-muted/40">
                    {draft.split('\n').map((_, i) => <div key={i}>{i + 1}</div>)}
                  </div>
                  <textarea
                    value={draft}
                    onChange={(e) => { setDraft(e.target.value); setDirty(true) }}
                    onKeyDown={(e) => { if ((e.ctrlKey || e.metaKey) && e.key === 's') { e.preventDefault(); save() } }}
                    spellCheck={false}
                    className="min-h-full w-full flex-1 resize-none bg-transparent p-3 leading-6 text-slate-100 focus:outline-none"
                  />
                </div>
              </>
            ) : (
              <div className="flex flex-1 flex-col items-center justify-center gap-2 text-muted">
                <Code2 size={28} className="opacity-40" />
                <p className="text-xs">Select or create a file to start coding</p>
              </div>
            )}
          </div>
        )}

        {tab === 'terminal' && (
          <div className="flex min-h-0 flex-1 flex-col bg-[#080a10]">
            <div className="flex items-center gap-2 border-b border-border/60 px-3 py-2">
              <Terminal size={13} className="text-emerald-400" />
              <input
                value={command}
                onChange={(e) => setCommand(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') run() }}
                placeholder="Allowlisted command…"
                className="flex-1 bg-transparent font-mono text-xs text-slate-100 focus:outline-none"
              />
              <button onClick={run} disabled={busy || !projectId} className="flex items-center gap-1 rounded-md bg-emerald-500/15 px-2.5 py-1 text-xs font-medium text-emerald-300 hover:bg-emerald-500/25 disabled:opacity-40">
                {busy ? <Loader2 size={12} className="animate-spin" /> : <Play size={12} />} Run
              </button>
            </div>
            <div className="min-h-0 flex-1 overflow-auto p-4 font-mono text-xs leading-relaxed text-slate-300">
              {termLines.length === 0 && <div className="text-muted/60">Commands run inside the sandbox workspace with allowlist + timeout (30s). Try: python3 -m compileall -q .</div>}
              {termLines.map((line, i) => <div key={i} className="whitespace-pre-wrap">{line || '\u00a0'}</div>)}
            </div>
          </div>
        )}

        {tab === 'preview' && (
          <div className="min-h-0 flex-1 bg-white">
            {htmlFile ? (
              <iframe title="Project preview" className="h-full w-full border-0" sandbox="allow-scripts" srcDoc={htmlFile.content} />
            ) : (
              <div className="flex h-full flex-col items-center justify-center gap-2 bg-[#0a0d14] text-muted">
                <Eye size={28} className="opacity-40" />
                <p className="text-xs">Add an index.html file to preview your web project</p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Right: AI coding assistant */}
      <div className="flex w-[320px] shrink-0 flex-col border-l border-border bg-[#0c0f17]">
        <div className="flex items-center gap-2 border-b border-border px-3.5 py-2.5">
          <Sparkles size={14} className="text-accent" />
          <span className="text-xs font-semibold text-white">AI Coding Assistant</span>
        </div>
        <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3">
          {aiMessages.length === 0 && (
            <div className="rounded-xl border border-border bg-[#111521] p-3 text-[11px] leading-relaxed text-muted">
              Ask about this project, request a new file, debug an error, or refactor code. Project files are included as context.
            </div>
          )}
          {aiMessages.map((m, i) => (
            <div key={i} className={m.role === 'user' ? 'rounded-xl rounded-tr-sm bg-[#1d1b38] px-3 py-2 text-xs text-slate-100' : 'text-xs'}>
              {m.role === 'assistant' ? <Markdown content={m.content} /> : m.content}
            </div>
          ))}
          {aiBusy && <div className="text-[11px] text-muted">Generating…</div>}
        </div>
        <div className="border-t border-border p-2.5">
          <div className="flex items-center gap-1.5 rounded-xl border border-border bg-[#121724] px-2 py-1.5 focus-within:border-accent/50">
            <input
              value={aiInput} onChange={(e) => setAiInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') askAI() }}
              placeholder="Ask AI about this project…"
              className="flex-1 bg-transparent text-xs text-white placeholder:text-muted/70 focus:outline-none"
            />
            <button onClick={askAI} disabled={aiBusy || !projectId} className="rounded-lg bg-accent/25 p-1.5 text-accent hover:bg-accent/40 disabled:opacity-40"><Send size={13} /></button>
          </div>
        </div>
      </div>
    </div>
  )
}
