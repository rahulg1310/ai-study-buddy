import { AlertCircle, X } from 'lucide-react'

// A small red message box. Shows nothing when there is no message.
export default function ErrorBanner({ message, onClose }) {
  if (!message) return null
  return (
    <div className="flex items-start gap-2.5 rounded-lg border border-coral/40 bg-coral/10 px-3.5 py-2.5 text-sm text-coral-dark">
      <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
      <p className="flex-1">{message}</p>
      {onClose && (
        <button onClick={onClose} aria-label="Dismiss" className="shrink-0 hover:text-ink">
          <X className="w-4 h-4" />
        </button>
      )}
    </div>
  )
}
