import { useState } from 'react'
import { FileText, FileType2, File, MoreVertical, Trash2, BookOpenText, MessageSquare, Layers, ListChecks } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

function formatSize(bytes) {
  if (!bytes) return ''
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function FileIcon({ filename = '' }) {
  const ext = filename.split('.').pop().toLowerCase()
  const props = { className: 'w-5 h-5', strokeWidth: 2 }
  if (ext === 'docx') return <FileType2 {...props} />
  if (ext === 'txt') return <File {...props} />
  return <FileText {...props} />
}

const DocumentCard = ({ doc, onDelete, onSummary }) => {
  const [menuOpen, setMenuOpen] = useState(false)
  const navigate = useNavigate()
  const ext = (doc.filename || '').split('.').pop().toUpperCase()

  const actions = [
    { label: 'Chat', icon: MessageSquare, to: '/chat' },
    { label: 'Cards', icon: Layers, to: '/flashcards' },
    { label: 'Quiz', icon: ListChecks, to: '/quizzes' },
  ]

  return (
    <div className="paper-card p-5 flex flex-col gap-4 relative">
      <div className="flex justify-between items-start">
        <div className="w-9 h-9 rounded-lg bg-chalk-blue/15 flex items-center justify-center text-chalk-blue-dark">
          <FileIcon filename={doc.filename} />
        </div>
        <div className="relative">
          <button onClick={() => setMenuOpen(!menuOpen)} aria-label="More options" className="p-1 rounded-md hover:bg-paper-line">
            <MoreVertical className="w-4 h-4" />
          </button>
          {menuOpen && (
            <div className="absolute right-0 mt-2 w-36 paper-card shadow-lg p-1 z-20" onMouseLeave={() => setMenuOpen(false)}>
              <button
                onClick={() => {
                  setMenuOpen(false)
                  onDelete(doc)
                }}
                className="flex items-center gap-2 w-full px-2 py-2 rounded-md text-sm text-coral-dark hover:bg-coral/10"
              >
                <Trash2 className="w-4 h-4" />
                Delete
              </button>
            </div>
          )}
        </div>
      </div>
      <div className="min-w-0">
        <h3 className="font-display text-lg text-ink truncate" title={doc.title}>
          {doc.title}
        </h3>
        <p className="text-xs text-pencil-soft mt-1">
          {ext} · {doc.pages} {doc.pages === 1 ? 'page' : 'pages'} · {formatSize(doc.size)} ·{' '}
          {new Date(doc.upload_date).toLocaleDateString()}
        </p>
      </div>
      <button
        onClick={() => onSummary(doc)}
        className="inline-flex items-center justify-center gap-2 text-sm font-semibold text-ink bg-highlighter/40 hover:bg-highlighter px-3 py-2 rounded-lg transition-colors"
      >
        <BookOpenText className="w-4 h-4" />
        {doc.has_summary ? 'Read summary' : 'Generate summary'}
      </button>
      <div className="grid grid-cols-3 gap-2 -mt-1">
        {actions.map((a) => (
          <button
            key={a.label}
            onClick={() => navigate(a.to, { state: { docId: doc.id } })}
            className="inline-flex items-center justify-center gap-1.5 text-xs font-medium text-pencil border border-paper-line rounded-lg py-1.5 hover:border-pencil/40 hover:text-ink"
          >
            <a.icon className="w-3.5 h-3.5" />
            {a.label}
          </button>
        ))}
      </div>
    </div>
  )
}

export default DocumentCard
