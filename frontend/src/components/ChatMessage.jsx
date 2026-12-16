import { Sparkles, BookMarked, AlertCircle } from 'lucide-react'
import ReactMarkdown from 'react-markdown'

const ChatMessage = ({ message }) => {
  const isUser = message.role === 'user'
  const isError = message.role === 'error'
  const sources = message.sources || []

  if (isError) {
    return (
      <div className="flex gap-2.5">
        <div className="w-7 h-7 rounded-full bg-coral/15 text-coral-dark flex items-center justify-center shrink-0 mt-0.5">
          <AlertCircle className="w-3.5 h-3.5" />
        </div>
        <div className="rounded-xl px-3.5 py-2.5 text-sm bg-coral/10 border border-coral/30 text-coral-dark max-w-[80%]">
          {message.content}
        </div>
      </div>
    )
  }

  return (
    <div className={`flex gap-2.5 ${isUser ? 'justify-end' : ''}`}>
      {!isUser && (
        <div className="w-7 h-7 rounded-full bg-ink text-highlighter flex items-center justify-center shrink-0 mt-0.5">
          <Sparkles className="w-3.5 h-3.5" />
        </div>
      )}
      <div className="max-w-[85%] sm:max-w-[70%]">
        <div
          className={`rounded-xl px-3.5 py-2.5 text-sm leading-relaxed markdown ${
            isUser ? 'bg-highlighter text-ink rounded-br-sm' : 'paper-card rounded-bl-sm'
          }`}
        >
          <ReactMarkdown>{message.content}</ReactMarkdown>
        </div>
        {!isUser && sources.length > 0 && (
          <div className="mt-1.5 space-y-1">
            {sources.map((source, i) => (
              <div key={i} className="flex items-start gap-1.5 text-xs text-pencil-soft px-1">
                <BookMarked className="w-3 h-3 mt-0.5 shrink-0" />
                <span>
                  <span className="font-semibold">{source.page ? `p. ${source.page}` : 'Excerpt'}</span> —{' '}
                  <span className="italic">"{source.snippet}"</span>
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

export default ChatMessage
