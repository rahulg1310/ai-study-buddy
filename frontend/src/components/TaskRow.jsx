import { useNavigate } from 'react-router-dom'
import { CheckCircle2, Circle, Clock, BookOpen, Layers, ListChecks, RotateCcw } from 'lucide-react'
import Badge from '../ui/Badge'

const TASK_INFO = {
  study: { icon: BookOpen, label: 'Study', tone: 'blue', to: '/chat' },
  flashcards: { icon: Layers, label: 'Flashcards', tone: 'sage', to: '/flashcards' },
  quiz: { icon: ListChecks, label: 'Quiz', tone: 'highlight', to: '/quizzes' },
  review: { icon: RotateCcw, label: 'Review', tone: 'coral', to: '/documents' },
}

// One task in a study plan, with a tick box and an "Open" shortcut to the right page
const TaskRow = ({ task, onToggle, today }) => {
  const navigate = useNavigate()
  const info = TASK_INFO[task.task_type] || TASK_INFO.study
  const overdue = !task.completed && task.date < today
  return (
    <div className={`flex items-start gap-3 p-3 rounded-lg ${task.completed ? 'opacity-60' : ''}`}>
      <button onClick={() => onToggle(task)} aria-label={task.completed ? 'Mark as not done' : 'Mark as done'} className="mt-0.5 shrink-0">
        {task.completed ? (
          <CheckCircle2 className="w-5 h-5 text-sage-dark" />
        ) : (
          <Circle className={`w-5 h-5 ${overdue ? 'text-coral' : 'text-pencil-soft'}`} />
        )}
      </button>
      <div className="flex-1 min-w-0">
        <p className={`text-sm font-medium text-ink ${task.completed ? 'line-through' : ''}`}>{task.title}</p>
        {task.description && <p className="text-xs text-pencil-soft mt-0.5">{task.description}</p>}
        <div className="flex flex-wrap items-center gap-2 mt-1.5">
          <Badge tone={info.tone}>
            <info.icon className="w-3 h-3" /> {info.label}
          </Badge>
          <span className="inline-flex items-center gap-1 text-xs text-pencil-soft">
            <Clock className="w-3 h-3" /> {task.minutes} min
          </span>
          {task.document_title && <span className="text-xs text-pencil-soft truncate max-w-48">· {task.document_title}</span>}
        </div>
      </div>
      {!task.completed && (
        <button
          onClick={() => navigate(info.to, { state: task.document_id ? { docId: task.document_id } : undefined })}
          className="shrink-0 text-xs font-semibold text-chalk-blue-dark hover:underline mt-0.5"
        >
          Open
        </button>
      )}
    </div>
  )
}

export default TaskRow
