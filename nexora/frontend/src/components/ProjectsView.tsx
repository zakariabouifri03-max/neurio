import { useState } from 'react'
import { FolderKanban, Plus, Trash2, Code2, FileCode2, X } from 'lucide-react'
import { api } from '../api'
import type { Project } from '../types'

export function ProjectsView({ projects, onRefresh, onOpenCoding, onNotify }: {
  projects: Project[]; onRefresh: () => void; onOpenCoding: (id: string) => void; onNotify: (m: string, err?: boolean) => void
}) {
  const [show, setShow] = useState(false)
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [language, setLanguage] = useState('python')

  const create = async () => {
    if (!name.trim()) return
    try {
      const p = await api.createProject({ name: name.trim(), description, language })
      setShow(false); setName(''); setDescription('')
      onRefresh(); onOpenCoding(p.id)
      onNotify(`Project "${p.name}" created`)
    } catch (e: any) { onNotify(e.message, true) }
  }

  const remove = async (id: string) => {
    try { await api.deleteProject(id); onRefresh() } catch (e: any) { onNotify(e.message, true) }
  }

  return (
    <div className="mx-auto h-full max-w-5xl overflow-y-auto px-6 py-8 animate-fade-up">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">Projects</h1>
          <p className="mt-1 text-xs text-muted">Manage code workspaces with file explorer, AI assistant, sandbox terminal and live preview.</p>
        </div>
        <button onClick={() => setShow(true)} className="flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-accent to-[#5a4cd8] px-4 py-2 text-xs font-semibold text-white hover:brightness-110"><Plus size={15} /> New Project</button>
      </div>

      <div className="mt-7 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {projects.map((p) => (
          <div key={p.id} className="group flex flex-col rounded-2xl border border-border bg-[#111521] p-5 transition hover:border-accent/40">
            <div className="flex items-start justify-between">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-accent/15 text-accent"><FolderKanban size={19} /></div>
              <button onClick={() => remove(p.id)} className="rounded-lg p-1.5 text-muted opacity-0 transition group-hover:opacity-100 hover:bg-white/5 hover:text-rose-400"><Trash2 size={14} /></button>
            </div>
            <div className="mt-4 text-sm font-semibold text-white">{p.name}</div>
            <div className="mt-1 line-clamp-2 text-xs text-muted">{p.description || 'No description'}</div>
            <div className="mt-4 flex items-center gap-3 text-[11px] text-muted">
              <span className="rounded bg-white/5 px-2 py-0.5 font-mono">{p.language}</span>
              <span className="flex items-center gap-1"><FileCode2 size={12} /> {p.file_count ?? 0} files</span>
            </div>
            <button onClick={() => onOpenCoding(p.id)} className="mt-5 flex items-center justify-center gap-1.5 rounded-lg border border-border bg-white/[0.03] py-2 text-xs font-medium text-slate-200 transition hover:border-accent/50 hover:bg-accent/10">
              <Code2 size={13} /> Open Workspace
            </button>
          </div>
        ))}
        {projects.length === 0 && (
          <div className="col-span-full flex flex-col items-center justify-center gap-3 rounded-2xl border border-dashed border-border py-16 text-muted">
            <FolderKanban size={30} className="opacity-40" />
            <p className="text-xs">No projects yet. Create one to start building with NEXORA AI.</p>
          </div>
        )}
      </div>

      {show && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md animate-fade-up rounded-2xl border border-border bg-[#121724] p-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">Create Project</h2>
              <button onClick={() => setShow(false)} className="text-muted hover:text-white"><X size={16} /></button>
            </div>
            <label className="mt-5 block text-xs font-medium text-slate-300">Name</label>
            <input autoFocus value={name} onChange={(e) => setName(e.target.value)} placeholder="my-awesome-app" className="mt-1.5 w-full rounded-lg border border-border bg-obsidian px-3 py-2 text-xs text-white focus:border-accent focus:outline-none" />
            <label className="mt-4 block text-xs font-medium text-slate-300">Description</label>
            <input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="What are you building?" className="mt-1.5 w-full rounded-lg border border-border bg-obsidian px-3 py-2 text-xs text-white focus:border-accent focus:outline-none" />
            <label className="mt-4 block text-xs font-medium text-slate-300">Primary language</label>
            <select value={language} onChange={(e) => setLanguage(e.target.value)} className="mt-1.5 w-full rounded-lg border border-border bg-obsidian px-3 py-2 text-xs text-white focus:outline-none">
              {['python', 'typescript', 'javascript', 'html', 'css', 'cpp', 'java', 'csharp', 'php', 'sql'].map((l) => <option key={l} value={l}>{l}</option>)}
            </select>
            <button onClick={create} disabled={!name.trim()} className="mt-6 w-full rounded-xl bg-gradient-to-r from-accent to-[#5a4cd8] py-2.5 text-xs font-semibold text-white disabled:opacity-40">Create & Open</button>
          </div>
        </div>
      )}
    </div>
  )
}
