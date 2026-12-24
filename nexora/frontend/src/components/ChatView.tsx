import { useEffect, useRef, useState } from 'react'
import {
  ArrowUp, Code2, Copy, Check, FileText, MessageSquare, Paperclip, RefreshCw,
  Sparkles, Square, X, Zap, Clock, BookOpen,
} from 'lucide-react'
import { Markdown } from './Markdown'
import type { Attachment, Message, Mode } from '../types'

interface Props {
  messages: Message[]
  conversationId: string | null
  selectedModel: string
  streaming: boolean
  streamText: string
  streamMeta: { model_id?: string; sources?: any[] } | null
  error: string | null
  username: string
  onSend: (content: string, attachments: Attachment[], mode: Mode) => void
  onStop: () => void
  onRegenerate: () => void
  onNewChat: () => void
  onUpload: (file: File) => Promise<Attachment>
}

const SUGGESTIONS = [
  { icon: Sparkles, title: 'Explain a concept', text: 'Explain how transformer attention works in simple terms with an analogy.' },
  { icon: Code2, title: 'Write clean code', text: 'Write a Python function that finds the longest palindromic substring, with a short explanation.' },
  { icon: BookOpen, title: 'Solve a problem', text: 'A train leaves at 9:00 at 60 km/h, another at 10:00 at 90 km/h on the same track. When does the second catch up?' },
  { icon: MessageSquare, title: 'Draft content', text: 'Draft a concise, confident product launch announcement for a local-first AI assistant.' },
]

export function ChatView({ messages, conversationId, selectedModel, streaming, streamText, streamMeta, error, username, onSend, onStop, onRegenerate, onNewChat, onUpload }: Props) {
  const [input, setInput] = useState('')
  const [mode, setMode] = useState<Mode>('chat')
  const [attachments, setAttachments] = useState<Attachment[]>([])
  const [uploading, setUploading] = useState(false)
  const [copiedId, setCopiedId] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const fileRef = useRef<HTMLInputElement>(null)
  const textRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, streamText])

  const submit = () => {
    const text = input.trim()
    if ((!text && attachments.length === 0) || streaming) return
    onSend(text || 'Analyze the attached files.', attachments, mode)
    setInput('')
    setAttachments([])
    if (textRef.current) textRef.current.style.height = 'auto'
  }

  const handleFiles = async (files: FileList | null) => {
    if (!files) return
    setUploading(true)
    try {
      for (const f of Array.from(files).slice(0, 3)) {
        const uploaded = await onUpload(f)
        setAttachments((prev) => [...prev, uploaded])
      }
    } catch { /* surfaced by app */ } finally { setUploading(false) }
  }

  const copy = async (id: string, content: string) => {

    try { await navigator.clipboard.writeText(content); setCopiedId(id); setTimeout(() => setCopiedId(null), 1500) } catch { /* ignore */ }
  }

  const hour = new Date().getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'
  const who = username ? `, ${username}` : ''
  const empty = messages.length === 0 && !streaming

  return (
    <div className="flex h-full flex-col">
      <div className="min-h-0 flex-1 overflow-y-auto">
        {empty ? (
          <div className="mx-auto flex min-h-full max-w-3xl flex-col items-center justify-center px-6 py-10 animate-fade-up">
            <div className="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl border border-accent/30 bg-gradient-to-br from-accent/25 to-accent2/15 shadow-glow">
              <Sparkles size={30} className="text-white" />
            </div>
            <h1 className="text-center text-3xl font-semibold tracking-tight text-white sm:text-4xl">
              {greeting}{who}
            </h1>
            <p className="mt-2 text-center text-sm text-muted">
              I'm NEXORA AI — your local-first intelligence for conversation, code and autonomous building.
            </p>
            <div className="mt-4 flex items-center gap-2 rounded-full border border-border bg-[#121724] px-3 py-1 text-[11px] text-muted">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              Running <span className="font-medium text-slate-200">{selectedModel}</span> on your hardware
            </div>
            <div className="mt-9 grid w-full grid-cols-1 gap-3 sm:grid-cols-2">
              {SUGGESTIONS.map(({ icon: Icon, title, text }) => (
                <button
                  key={title}
                  onClick={() => onSend(text, [], 'chat')}
                  className="group rounded-xl border border-border bg-[#111521]/80 p-4 text-left transition hover:border-accent/40 hover:bg-[#151a28]"
                >
                  <div className="flex items-center gap-2 text-xs font-semibold text-slate-200">
                    <Icon size={14} className="text-accent" /> {title}
                  </div>
                  <div className="mt-1.5 text-[12px] leading-relaxed text-muted group-hover:text-slate-300">{text}</div>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="mx-auto max-w-3xl space-y-6 px-5 py-7">
            {messages.map((m) => (
              <div key={m.id} className={`flex gap-3.5 animate-fade-up ${m.role === 'user' ? 'justify-end' : ''}`}>
                {m.role !== 'user' && (
                  <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-accent/30 bg-gradient-to-br from-accent/25 to-accent2/15">
                    <Sparkles size={15} className="text-white" />
                  </div>
                )}
                <div className={`min-w-0 ${m.role === 'user' ? 'max-w-[82%]' : 'flex-1'}`}>
                  {m.role === 'user' ? (
                    <div className="rounded-2xl rounded-tr-sm border border-accent/25 bg-[#1d1b38] px-4 py-3 text-[14px] leading-relaxed text-slate-100">
                      {m.content}
                    </div>
                  ) : (
                    <>
                      <Markdown content={m.content} />
                      <div className="mt-2 flex items-center gap-3 text-[11px] text-muted/80">
                        <button onClick={() => copy(m.id, m.content)} className="flex items-center gap-1 hover:text-white">
                          {copiedId === m.id ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
                          {copiedId === m.id ? 'Copied' : 'Copy'}
                        </button>
                        <button onClick={onRegenerate} className="flex items-center gap-1 hover:text-white"><RefreshCw size={12} /> Regenerate</button>
                        {m.latency_ms ? <span className="flex items-center gap-1"><Clock size={11} /> {(m.latency_ms / 1000).toFixed(1)}s</span> : null}
                        {m.model_id && <span className="truncate">{m.model_id}</span>}
                      </div>
                    </>
                  )}
                </div>
              </div>
            ))}

            {streaming && (
              <div className="flex gap-3.5 animate-fade-up">
                <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-accent/30 bg-gradient-to-br from-accent/25 to-accent2/15">
                  <Sparkles size={15} className="text-white" />
                </div>
                <div className="min-w-0 flex-1">
                  {streamText ? <Markdown content={streamText} /> : (
                    <div className="flex items-center gap-1.5 py-2 text-xs text-muted">
                      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-accent" />
                      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-accent" style={{ animationDelay: '0.2s' }} />
                      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-accent" style={{ animationDelay: '0.4s' }} />
                      <span className="ml-2">Generating with {streamMeta?.model_id}…</span>
                    </div>
                  )}
                </div>
              </div>
            )}
            {error && <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">{error}</div>}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* Composer */}
      <div className="shrink-0 px-4 pb-4 pt-2">
        <div className="mx-auto max-w-3xl">
          {attachments.length > 0 && (
            <div className="mb-2 flex flex-wrap gap-2">
              {attachments.map((a) => (
                <div key={a.id} className="flex items-center gap-1.5 rounded-lg border border-border bg-[#151a28] px-2.5 py-1 text-[11px] text-slate-200">
                  <FileText size={12} className="text-accent2" /> {a.filename}
                  <button onClick={() => setAttachments((p) => p.filter((x) => x.id !== a.id))} className="text-muted hover:text-rose-400"><X size={12} /></button>
                </div>
              ))}
            </div>
          )}
          <div className="rounded-2xl border border-border bg-[#121724] shadow-lg transition focus-within:border-accent/55 focus-within:shadow-glow">
            <div className="flex items-center gap-2 px-3 pt-2.5">
              <button
                onClick={() => setMode(mode === 'chat' ? 'coding' : 'chat')}
                className={`flex items-center gap-1.5 rounded-md px-2 py-1 text-[11px] font-medium transition ${
                  mode === 'coding' ? 'bg-accent/20 text-accent' : 'text-muted hover:bg-white/5 hover:text-slate-200'
                }`}
              >
                {mode === 'coding' ? <Code2 size={12} /> : <MessageSquare size={12} />}
                {mode === 'coding' ? 'Coding mode' : 'Chat mode'}
              </button>
              {streamMeta?.sources && streamMeta.sources.length > 0 && (
                <span className="text-[10px] text-muted">{streamMeta.sources.length} knowledge sources used</span>
              )}
            </div>
            <div className="flex items-end gap-2 px-3 pb-2.5 pt-1">
              <input ref={fileRef} type="file" multiple className="hidden" onChange={(e) => { handleFiles(e.target.files); e.target.value = '' }} />
              <button onClick={() => fileRef.current?.click()} title="Attach files" className="rounded-lg p-2 text-muted hover:bg-white/5 hover:text-white">
                <Paperclip size={16} />
              </button>
              <textarea
                ref={textRef}
                rows={1}
                value={input}
                onChange={(e) => {
                  setInput(e.target.value)
                  e.target.style.height = 'auto'
                  e.target.style.height = Math.min(e.target.scrollHeight, 180) + 'px'
                }}
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit() } }}
                placeholder={mode === 'coding' ? 'Ask me to write, debug or refactor code…' : 'Message NEXORA AI…'}
                className="max-h-[180px] min-h-[36px] flex-1 resize-none bg-transparent py-2 text-sm text-slate-100 placeholder:text-muted/70 focus:outline-none"
              />
              {streaming ? (
                <button onClick={onStop} className="flex h-9 w-9 items-center justify-center rounded-xl bg-rose-500/20 text-rose-300 hover:bg-rose-500/30"><Square size={14} /></button>
              ) : (
                <button
                  onClick={submit}
                  disabled={!input.trim() && attachments.length === 0}
                  className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-[#5a4cd8] text-white transition hover:brightness-110 disabled:opacity-40"
                ><ArrowUp size={17} /></button>
              )}
            </div>
          </div>
          <div className="mt-2 flex items-center justify-between px-1 text-[10px] text-muted/70">
            <span className="flex items-center gap-1"><Zap size={10} /> {uploading ? 'Uploading…' : 'Real local inference · context & retrieval active'}</span>
            <span>Enter to send · Shift+Enter for newline</span>
          </div>
        </div>
      </div>
    </div>
  )
}
