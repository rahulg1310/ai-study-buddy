import { useCallback, useContext, useEffect, useState } from 'react'
import {
  CalendarRange,
  Plus,
  ArrowLeft,
  Trash2,
  LoaderCircle,
  RotateCcw,
  AlertTriangle,
  ChevronDown,
  ChevronRight,
} from 'lucide-react'
import api, { errorMessage, localToday } from '../api'
import PageLayout from '../components/PageLayout'
import Modal from '../components/Modal'
import EmptyState from '../ui/EmptyState'
import ErrorBanner from '../ui/ErrorBanner'
import Badge from '../ui/Badge'
import { DocData } from '../context/DocumentsContext'
import TaskRow from '../components/TaskRow'


function formatDay(isoDate, today) {
  if (isoDate === today) return 'Today'
  const date = new Date(`${isoDate}T00:00:00`)
  const diff = Math.round((date - new Date(`${today}T00:00:00`)) / 86400000)
  if (diff === 1) return 'Tomorrow'
  if (diff === -1) return 'Yesterday'
  return date.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' })
}

function daysLeftLabel(days) {
  if (days < 0) return 'Exam passed'
  if (days === 0) return 'Exam today!'
  if (days === 1) return '1 day left'
  return `${days} days left`
}

/* ---------------------------------------------------------------- create form */

const CreatePlanModal = ({ open, onClose, onCreated }) => {
  const { docs } = useContext(DocData)
  const today = localToday()
  const [title, setTitle] = useState('')
  const [examDate, setExamDate] = useState('')
  const [selected, setSelected] = useState([])
  const [minutes, setMinutes] = useState(60)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  function toggle(id) {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  async function submit(e) {
    e.preventDefault()
    setError('')
    if (!examDate) return setError('Pick your exam date.')
    if (examDate <= today) return setError('The exam date must be after today.')
    if (selected.length === 0) return setError('Pick at least one document to study.')
    setSaving(true)
    try {
      const res = await api.post('/plans', {
        title: title.trim() || null,
        exam_date: examDate,
        start_date: today,
        document_ids: selected,
        minutes_per_day: minutes,
      })
      setTitle('')
      setExamDate('')
      setSelected([])
      onCreated(res.data)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal open={open} onClose={saving ? () => {} : onClose} title="New study plan">
      {saving ? (
        <div className="flex flex-col items-center gap-3 py-12 text-sm text-pencil-soft text-center">
          <LoaderCircle className="w-7 h-7 animate-spin" />
          Grace is reading your documents and planning your days…
        </div>
      ) : docs.length === 0 ? (
        <p className="text-sm text-pencil-soft">Upload a document first — the plan is built from your notes.</p>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="plan-title">
              Name <span className="text-pencil-soft font-normal">(optional)</span>
            </label>
            <input
              id="plan-title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Operating Systems mid-term"
              className="w-full px-3 py-2.5 rounded-lg border border-pencil/25 bg-paper-card text-sm text-ink outline-none focus:border-chalk-blue-dark"
            />
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="plan-date">
                Exam date
              </label>
              <input
                id="plan-date"
                type="date"
                min={today}
                value={examDate}
                onChange={(e) => setExamDate(e.target.value)}
                className="w-full px-3 py-2.5 rounded-lg border border-pencil/25 bg-paper-card text-sm text-ink outline-none focus:border-chalk-blue-dark"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-ink mb-1.5" htmlFor="plan-minutes">
                Time per day
              </label>
              <select
                id="plan-minutes"
                value={minutes}
                onChange={(e) => setMinutes(Number(e.target.value))}
                className="w-full px-3 py-2.5 rounded-lg border border-pencil/25 bg-paper-card text-sm text-ink outline-none focus:border-chalk-blue-dark"
              >
                {[30, 45, 60, 90, 120, 180].map((m) => (
                  <option key={m} value={m}>
                    {m >= 60 ? `${m / 60} hour${m > 60 ? 's' : ''}` : `${m} minutes`}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <p className="text-sm font-medium text-ink mb-1.5">Documents to cover</p>
            <div className="max-h-48 overflow-y-auto scrollbar-thin space-y-1.5 pr-1">
              {docs.map((doc) => (
                <label
                  key={doc.id}
                  className={`flex items-center gap-2.5 px-3 py-2 rounded-lg border cursor-pointer text-sm ${
                    selected.includes(doc.id) ? 'border-ink bg-highlighter/15 text-ink' : 'border-paper-line text-pencil'
                  }`}
                >
                  <input type="checkbox" checked={selected.includes(doc.id)} onChange={() => toggle(doc.id)} className="accent-ink" />
                  <span className="truncate">{doc.title}</span>
                </label>
              ))}
            </div>
          </div>
          <ErrorBanner message={error} />
          <div className="flex justify-end gap-3 pt-1">
            <button type="button" onClick={onClose} className="px-4 py-2 rounded-lg border border-paper-line text-sm font-medium hover:bg-paper-line/50">
              Cancel
            </button>
            <button type="submit" className="px-4 py-2 rounded-lg bg-highlighter hover:bg-highlighter-dark text-ink text-sm font-semibold">
              Build my plan
            </button>
          </div>
        </form>
      )}
    </Modal>
  )
}

/* ---------------------------------------------------------------- plan detail */

const PlanDetail = ({ planId, onBack, onDeleted }) => {
  const today = localToday()
  const [plan, setPlan] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [showPast, setShowPast] = useState(false)

  const load = useCallback(
    () =>
      api
        .get(`/plans/${planId}`, { params: { today } })
        .then((res) => setPlan(res.data))
        .catch((err) => setError(errorMessage(err))),
    [planId, today],
  )

  useEffect(() => {
    let cancelled = false
    api
      .get(`/plans/${planId}`, { params: { today } })
      .then((res) => !cancelled && setPlan(res.data))
      .catch((err) => !cancelled && setError(errorMessage(err)))
    return () => {
      cancelled = true
    }
  }, [planId, today])

  async function toggleTask(task) {
    // update the screen straight away, then save
    setPlan((p) => ({
      ...p,
      tasks: p.tasks.map((t) => (t.id === task.id ? { ...t, completed: !t.completed } : t)),
      completed_tasks: p.completed_tasks + (task.completed ? -1 : 1),
    }))
    try {
      await api.patch(`/study-tasks/${task.id}`, { completed: !task.completed })
    } catch (err) {
      setError(errorMessage(err))
      load()
    }
  }

  async function reschedule() {
    setBusy(true)
    try {
      const res = await api.post(`/plans/${planId}/reschedule`, { today })
      setPlan(res.data)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    if (!window.confirm('Delete this study plan?')) return
    try {
      await api.delete(`/plans/${planId}`)
      onDeleted(planId)
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  if (!plan) {
    return (
      <div className="space-y-4">
        <ErrorBanner message={error} />
        {!error && (
          <div className="flex justify-center py-20 text-pencil-soft">
            <LoaderCircle className="w-6 h-6 animate-spin" />
          </div>
        )}
      </div>
    )
  }

  const progress = plan.tasks.length ? Math.round((plan.tasks.filter((t) => t.completed).length / plan.tasks.length) * 100) : 0
  const overdue = plan.tasks.filter((t) => !t.completed && t.date < today)
  const byDate = {}
  for (const task of plan.tasks) (byDate[task.date] ||= []).push(task)
  const dates = Object.keys(byDate).sort()
  const pastDates = dates.filter((d) => d < today)
  const upcomingDates = dates.filter((d) => d >= today)

  const dayBlock = (date) => {
    const tasks = byDate[date]
    const done = tasks.filter((t) => t.completed).length
    const minutes = tasks.reduce((sum, t) => sum + (t.minutes || 0), 0)
    return (
      <div key={date} className={`paper-card p-2 ${date === today ? 'ring-2 ring-highlighter' : ''}`}>
        <div className="flex items-center justify-between px-3 pt-2 pb-1">
          <h3 className="font-display text-base text-ink">{formatDay(date, today)}</h3>
          <span className="text-xs text-pencil-soft">
            {done}/{tasks.length} done · ~{minutes} min
          </span>
        </div>
        {tasks.map((task) => (
          <TaskRow key={task.id} task={task} onToggle={toggleTask} today={today} />
        ))}
      </div>
    )
  }

  return (
    <div className="space-y-5">
      <button onClick={onBack} className="inline-flex items-center gap-1.5 text-sm font-medium text-pencil-soft hover:text-ink">
        <ArrowLeft className="w-4 h-4" /> All plans
      </button>
      <ErrorBanner message={error} onClose={() => setError('')} />

      <div className="paper-card p-5">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <h2 className="font-display text-2xl text-ink">{plan.title}</h2>
            <p className="text-sm text-pencil-soft mt-1">
              Exam on {new Date(`${plan.exam_date}T00:00:00`).toLocaleDateString(undefined, { dateStyle: 'long' })} ·{' '}
              {daysLeftLabel(plan.days_left)} · {plan.minutes_per_day} min/day
            </p>
            <p className="text-xs text-pencil-soft mt-1 truncate">{plan.documents.map((d) => d.title).join(' · ')}</p>
          </div>
          <button onClick={remove} aria-label="Delete plan" className="p-2 rounded-lg text-pencil-soft hover:text-coral-dark hover:bg-coral/10 shrink-0">
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
        <div className="mt-4">
          <div className="flex justify-between text-xs text-pencil-soft mb-1.5">
            <span>Progress</span>
            <span>{progress}%</span>
          </div>
          <div className="h-2.5 rounded-full bg-paper-line overflow-hidden">
            <div className="h-full bg-sage transition-all" style={{ width: `${progress}%` }} />
          </div>
        </div>
      </div>

      {overdue.length > 0 && plan.days_left > 0 && (
        <div className="flex flex-col sm:flex-row sm:items-center gap-3 justify-between rounded-lg border border-coral/40 bg-coral/10 px-4 py-3">
          <p className="flex items-center gap-2 text-sm text-coral-dark">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            You missed {overdue.length} {overdue.length === 1 ? 'task' : 'tasks'}. No stress — spread them over the days left?
          </p>
          <button
            onClick={reschedule}
            disabled={busy}
            className="shrink-0 inline-flex items-center gap-1.5 text-sm font-semibold bg-ink text-paper px-3 py-1.5 rounded-lg disabled:opacity-60"
          >
            <RotateCcw className="w-4 h-4" /> {busy ? 'Moving…' : 'Reschedule'}
          </button>
        </div>
      )}

      {upcomingDates.length === 0 && <p className="text-sm text-pencil-soft">No upcoming tasks — good luck in your exam! 🍀</p>}
      <div className="space-y-4">{upcomingDates.map(dayBlock)}</div>

      {pastDates.length > 0 && (
        <div>
          <button onClick={() => setShowPast(!showPast)} className="inline-flex items-center gap-1 text-sm font-medium text-pencil-soft hover:text-ink">
            {showPast ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
            Past days ({pastDates.length})
          </button>
          {showPast && <div className="space-y-4 mt-3">{pastDates.map(dayBlock)}</div>}
        </div>
      )}
    </div>
  )
}

/* ---------------------------------------------------------------- page */

const Studyplan = () => {
  const today = localToday()
  const [plans, setPlans] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [creating, setCreating] = useState(false)
  const [openPlanId, setOpenPlanId] = useState(null)

  const loadPlans = useCallback(
    () =>
      api
        .get('/plans', { params: { today } })
        .then((res) => setPlans(res.data))
        .catch((err) => setError(errorMessage(err)))
        .finally(() => setLoading(false)),
    [today],
  )

  useEffect(() => {
    let cancelled = false
    api
      .get('/plans', { params: { today } })
      .then((res) => !cancelled && setPlans(res.data))
      .catch((err) => !cancelled && setError(errorMessage(err)))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [today])

  const newPlanButton = (
    <button
      onClick={() => setCreating(true)}
      className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink bg-highlighter hover:bg-highlighter-dark px-3 py-2 rounded-lg"
    >
      <Plus className="w-4 h-4" /> <span className="hidden sm:inline">New plan</span>
    </button>
  )

  return (
    <PageLayout title="Study Plan" actions={newPlanButton}>
      <div className="w-full max-w-4xl mx-auto px-4 sm:px-6 py-6 space-y-5">
        {openPlanId ? (
          <PlanDetail
            key={openPlanId}
            planId={openPlanId}
            onBack={() => {
              setOpenPlanId(null)
              loadPlans()
            }}
            onDeleted={(id) => {
              setOpenPlanId(null)
              setPlans((prev) => prev.filter((p) => p.id !== id))
            }}
          />
        ) : loading ? (
          <div className="flex justify-center py-20 text-pencil-soft">
            <LoaderCircle className="w-6 h-6 animate-spin" />
          </div>
        ) : (
          <>
            <ErrorBanner message={error} onClose={() => setError('')} />
            {plans.length === 0 ? (
              <EmptyState
                icon={CalendarRange}
                title="No study plan yet"
                description="Tell Grace your exam date and which notes to cover. You'll get a day-by-day plan with study, flashcard and quiz tasks."
                action={newPlanButton}
              />
            ) : (
              <div className="grid sm:grid-cols-2 gap-4">
                {plans.map((plan) => (
                  <button key={plan.id} onClick={() => setOpenPlanId(plan.id)} className="paper-card p-5 text-left hover:border-pencil/30 transition-colors">
                    <div className="flex items-start justify-between gap-3">
                      <h3 className="font-display text-lg text-ink">{plan.title}</h3>
                      <Badge tone={plan.days_left <= 3 ? 'coral' : 'blue'}>{daysLeftLabel(plan.days_left)}</Badge>
                    </div>
                    <p className="text-xs text-pencil-soft mt-1 truncate">{plan.documents.map((d) => d.title).join(' · ')}</p>
                    <div className="h-2 rounded-full bg-paper-line overflow-hidden mt-4">
                      <div className="h-full bg-sage" style={{ width: `${plan.progress}%` }} />
                    </div>
                    <div className="flex justify-between text-xs text-pencil-soft mt-2">
                      <span>
                        {plan.completed_tasks}/{plan.total_tasks} tasks done
                      </span>
                      <span>
                        {plan.today_tasks.length > 0
                          ? `${plan.today_tasks.filter((t) => !t.completed).length} left today`
                          : 'Nothing today'}
                        {plan.overdue_tasks > 0 && <span className="text-coral-dark"> · {plan.overdue_tasks} missed</span>}
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </>
        )}
      </div>
      <CreatePlanModal
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(plan) => {
          setCreating(false)
          setPlans((prev) => [...prev, plan])
          setOpenPlanId(plan.id)
        }}
      />
    </PageLayout>
  )
}

export default Studyplan
