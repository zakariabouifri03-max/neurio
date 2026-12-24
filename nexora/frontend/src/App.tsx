import { useCallback, useEffect, useRef, useState } from 'react'
import { Sidebar } from './components/Sidebar'
import { TopBar } from './components/TopBar'
import { ChatView } from './components/ChatView'
import { CodingWorkspace } from './components/CodingWorkspace'
import { ProjectsView } from './components/ProjectsView'
import { AgentWorkspace } from './components/AgentWorkspace'
import { SettingsView } from './components/SettingsView'
import { EvaluationsView } from './components/EvaluationsView'
import { api, streamChat } from './api'
import type { Attachment, Conversation, HardwareProfile, Message, ModelInfo, Project, View, Mode } from './types'

const TITLES: Record<View, string> = {
  chat: 'NEXORA Chat', coding: 'AI Coding', projects: 'Projects',
  agent: 'Agent Workspace', evaluations: 'Evaluations', settings: 'Settings',
}

export default function App() {
  const [view, setView] = useState<View>('chat')
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeConvId, setActiveConvId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const [models, setModels] = useState<ModelInfo[]>([])
  const [selectedModel, setSelectedModel] = useState('')
  const [hardware, setHardware] = useState<HardwareProfile | null>(null)
  const [settings, setSettings] = useState<Record<string, string>>({})
  const [streaming, setStreaming] = useState(false)
  const [streamText, setStreamText] = useState('')
  const [streamMeta, setStreamMeta] = useState<{ model_id?: string; sources?: any[] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [toast, setToast] = useState<{ text: string; error?: boolean } | null>(null)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [preferredProjectId, setPreferredProjectId] = useState<string | undefined>(undefined)
  const abortRef = useRef<AbortController | null>(null)
  const lastPromptRef = useRef<{ content: string; attachments: Attachment[]; mode: Mode } | null>(null)

  const notify = useCallback((text: string, isError = false) => {
    setToast({ text, error: isError })
    setTimeout(() => setToast((t) => (t?.text === text ? null : t)), 3500)
  }, [])

  const refreshConversations = useCallback(async () => {
    try { setConversations((await api.conversations()).conversations) } catch { /* ignore */ }
  }, [])
  const refreshProjects = useCallback(async () => {
    try { setProjects((await api.projects()).projects) } catch { /* ignore */ }
  }, [])
  const refreshModels = useCallback(async () => {
    try {
      const d = await api.models()
      setModels(d.models)
      setSelectedModel((cur) => cur || d.default_model || d.models.find((m) => m.available)?.id || '')
    } catch { /* ignore */ }
  }, [])

  useEffect(() => {
    Promise.all([
      api.hardware().then(setHardware).catch(() => {}),
      api.settings().then(setSettings).catch(() => {}),
      refreshModels(), refreshConversations(), refreshProjects(),
    ])
  }, [refreshModels, refreshConversations, refreshProjects])

  const openConversation = async (id: string) => {
    try {
      const conv = await api.conversation(id)
      setActiveConvId(id)
      setMessages(conv.messages || [])
      if (conv.model_id) setSelectedModel(conv.model_id)
      setView('chat')
      setError(null)
    } catch (e: any) { notify(e.message, true) }
  }

  const newChat = () => {
    if (streaming) abortRef.current?.abort()
    setActiveConvId(null)
    setMessages([])
    setStreamText('')
    setError(null)
    setView('chat')
  }

  const send = async (content: string, attachments: Attachment[], mode: Mode, retry = false) => {
    if (streaming) return
    if (!retry) lastPromptRef.current = { content, attachments, mode }
    setError(null)
    setStreamText('')
    setStreamMeta(null)
    setStreaming(true)
    abortRef.current = new AbortController()

    let cid = activeConvId
    if (!cid) {
      // Optimistic user message; real one arrives in meta event
      setMessages([{ id: 'temp-user', conversation_id: '', role: 'user', content, created_at: Date.now() }])
    } else {
      setMessages((p) => [...p, { id: 'temp-user', conversation_id: cid!, role: 'user', content, created_at: Date.now() }])
    }

    try {
      await streamChat(
        {
          conversation_id: cid,
          content,
          model_id: selectedModel,
          mode,
          attachment_ids: attachments.map((a) => a.id),
          use_memory: settings.use_memory !== 'false',
          use_retrieval: settings.use_retrieval !== 'false',
        },
        (ev) => {
          if (ev.type === 'meta') {
            cid = ev.data.conversation_id
            setActiveConvId(cid)
            setStreamMeta({ model_id: ev.data.model_id, sources: ev.data.sources })
            setMessages((p) => p.map((m) => m.id === 'temp-user' ? ev.data.user_message : m))
            refreshConversations()
          } else if (ev.type === 'token') {
            setStreamText((p) => p + (ev.data.text || ''))
          } else if (ev.type === 'done') {
            setMessages((p) => [...p.filter((m) => m.id !== 'temp-assistant'), ev.data.message])
            setStreamText('')
            refreshConversations()
          } else if (ev.type === 'error') {
            setError(ev.data.message || 'Inference error')
          }
        },
        abortRef.current.signal,
      )
    } catch (e: any) {
      if (e.name !== 'AbortError') setError(e.message)
    } finally {
      setStreaming(false)
      setStreamText('')
    }
  }

  const regenerate = () => {
    const last = [...messages].reverse().find((m) => m.role === 'user')
    if (last) send(last.content, lastPromptRef.current?.attachments || [], lastPromptRef.current?.mode || 'chat', true)
  }

  return (
    <div className="flex h-screen w-full overflow-hidden bg-obsidian text-slate-100">
      {/* Desktop sidebar */}
      <div className="hidden lg:block">
        <Sidebar
          view={view} setView={setView} conversations={conversations} activeConvId={activeConvId}
          onSelectConv={openConversation} onNewChat={newChat}
          onDeleteConv={async (id) => { await api.deleteConversation(id); if (activeConvId === id) newChat(); refreshConversations() }}
          onRenameConv={async (id, title) => { await api.renameConversation(id, title); refreshConversations() }}
        />
      </div>
      {/* Mobile sidebar overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="absolute inset-0 bg-black/70" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10">
            <Sidebar
              view={view} setView={setView} conversations={conversations} activeConvId={activeConvId}
              onSelectConv={openConversation} onNewChat={newChat} onClose={() => setMobileOpen(false)}
              onDeleteConv={async (id) => { await api.deleteConversation(id); refreshConversations() }}
              onRenameConv={async (id, title) => { await api.renameConversation(id, title); refreshConversations() }}
            />
          </div>
        </div>
      )}

      <main className="flex min-w-0 flex-1 flex-col">
        <TopBar
          title={TITLES[view]} models={models} selectedModel={selectedModel}
          onSelectModel={setSelectedModel} hardware={hardware} view={view}
          onOpenMenu={() => setMobileOpen(true)} onOpenSettings={() => setView('settings')}
        />
        <div className="min-h-0 flex-1">
          {view === 'chat' && (
            <ChatView
              messages={messages} conversationId={activeConvId} selectedModel={selectedModel}
              streaming={streaming} streamText={streamText} streamMeta={streamMeta} error={error}
              username={settings.username || ''} onSend={send}
              onStop={() => abortRef.current?.abort()} onRegenerate={regenerate} onNewChat={newChat}
              onUpload={api.upload}
            />
          )}
          {view === 'coding' && <CodingWorkspace projects={projects} selectedModel={selectedModel} initialProjectId={preferredProjectId} onRefreshProjects={refreshProjects} onNotify={notify} />}
          {view === 'projects' && <ProjectsView projects={projects} onRefresh={refreshProjects} onOpenCoding={(id) => { setPreferredProjectId(id); refreshProjects().then(() => setView('coding')) }} onNotify={notify} />}
          {view === 'agent' && <AgentWorkspace projects={projects} selectedModel={selectedModel} onNotify={notify} />}
          {view === 'evaluations' && <EvaluationsView selectedModel={selectedModel} onNotify={notify} />}
          {view === 'settings' && (
            <SettingsView hardware={hardware} models={models} selectedModel={selectedModel}
              onSelectModel={setSelectedModel} onRefreshModels={refreshModels} onNotify={notify} />
          )}
        </div>
      </main>

      {toast && (
        <div className={`fixed bottom-5 right-5 z-50 max-w-sm animate-fade-up rounded-xl border px-4 py-3 text-xs shadow-2xl ${
          toast.error ? 'border-rose-500/40 bg-[#25131b] text-rose-200' : 'border-accent/40 bg-[#18162e] text-slate-100'
        }`}>{toast.text}</div>
      )}
    </div>
  )
}
