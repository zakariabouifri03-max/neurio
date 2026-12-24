import { useState, type ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import rehypeHighlight from 'rehype-highlight'
import { Check, Copy } from 'lucide-react'

function textOf(node: ReactNode): string {
  if (typeof node === 'string' || typeof node === 'number') return String(node)
  if (Array.isArray(node)) return node.map(textOf).join('')
  if (node && typeof node === 'object' && 'props' in (node as any)) {
    return textOf((node as any).props?.children)
  }
  return ''
}

function CodeBlock({ language, code, children }: { language: string; code: string; children: ReactNode }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
      setTimeout(() => setCopied(false), 1600)
    } catch { /* clipboard unavailable */ }
  }
  return (
    <div className="my-3 overflow-hidden rounded-xl border border-border bg-[#0b0e16]">
      <div className="flex items-center justify-between border-b border-border/80 bg-[#121724] px-3.5 py-2">
        <span className="font-mono text-[11px] uppercase tracking-wider text-accent2">{language || 'code'}</span>
        <button onClick={copy} className="flex items-center gap-1.5 rounded-md px-2 py-1 text-xs text-muted transition hover:bg-white/5 hover:text-white">
          {copied ? <Check size={13} className="text-emerald-400" /> : <Copy size={13} />}
          {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
      <pre className="overflow-x-auto p-4 text-[13px] leading-relaxed font-mono">{children}</pre>
    </div>
  )
}

export function Markdown({ content }: { content: string }) {
  return (
    <div className="markdown break-words">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[[rehypeHighlight, { detect: true, ignoreMissing: true }]]}
        components={{
          pre({ children }) {
            const codeEl = (children as any[])?.[0]
            const className: string = codeEl?.props?.className || ''
            const lang = className.match(/language-([\w+-]+)/)?.[1] || 'text'
            return <CodeBlock language={lang} code={textOf(codeEl?.props?.children).replace(/\n$/, '')}>{children}</CodeBlock>
          },
          a({ href, children }) {
            return <a href={href} target="_blank" rel="noreferrer">{children}</a>
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  )
}
