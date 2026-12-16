import { useContext, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Flame, Layers, Target, FileText, ArrowRight, Upload, CalendarRange, Plus } from 'lucide-react'
import api, { localToday } from '../api'
import PageLayout from '../components/PageLayout'
import StatsCard from '../components/StatsCard'
import TaskRow from '../components/TaskRow'
import EmptyState from '../ui/EmptyState'
import { UserData } from '../context/UserContext'
import { DocData } from '../context/DocumentsContext'

function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

const Dashboard = () => {
  const { user } = useContext(UserData)
  const { docs } = useContext(DocData)
  const navigate = useNavigate()
  const today = localToday()
  const [stats, setStats] = useState(null)
  const [plans, setPlans] = useState([])

  useEffect(() => {
    api
      .get('/analytics', { params: { today, tz_offset: new Date().getTimezoneOffset() } })
      .then((res) => setStats(res.data))
      .catch(() => {})
    api
      .get('/plans', { params: { today } })
      .then((res) => setPlans(res.data.filter((p) => p.days_left >= 0)))
      .catch(() => {})
  }, [today])

  const todayTasks = plans.flatMap((p) => p.today_tasks.map((t) => ({ ...t, planTitle: p.title })))

  async function toggleTask(task) {
    setPlans((prev) =>
      prev.map((p) => ({
        ...p,
        today_tasks: p.today_tasks.map((t) => (t.id === task.id ? { ...t, completed: !t.completed } : t)),
      })),
    )
    try {
      await api.patch(`/study-tasks/${task.id}`, { completed: !task.completed })
    } catch {
      // put it back if saving failed
      setPlans((prev) =>
        prev.map((p) => ({
          ...p,
          today_tasks: p.today_tasks.map((t) => (t.id === task.id ? { ...t, completed: task.completed } : t)),
        })),
      )
    }
  }

  const totals = stats?.totals
  const nextExam = plans[0]

  return (
    <PageLayout title="Dashboard">
      <div className="w-full max-w-6xl mx-auto px-4 sm:px-6 py-6 space-y-7">
        <div>
          <h2 className="font-display text-2xl text-ink mb-1">
            {greeting()}, {user?.name?.split(' ')[0]}!
          </h2>
          <p className="text-sm text-pencil-soft">
            {nextExam
              ? `${nextExam.days_left === 0 ? 'Your exam is today' : `${nextExam.days_left} ${nextExam.days_left === 1 ? 'day' : 'days'} until ${nextExam.title}`} — let's keep going.`
              : 'What are we studying today?'}
          </p>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <StatsCard icon={Flame} tone="coral" value={stats ? `${stats.streak.current}` : '–'} label="Day streak" />
          <StatsCard icon={Layers} tone="sage" value={totals ? totals.flashcards_due : '–'} label="Flashcards due" />
          <StatsCard
            icon={Target}
            tone="highlight"
            value={totals?.average_score != null ? `${totals.average_score}%` : '–'}
            label="Average quiz score"
          />
          <StatsCard icon={FileText} tone="blue" value={docs.length} label="Documents" />
        </div>

        <div className="grid lg:grid-cols-5 gap-6">
          {/* Today's plan */}
          <div className="lg:col-span-3 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-display text-lg text-ink">Today's plan</h3>
              <button onClick={() => navigate('/plan')} className="text-sm font-medium text-chalk-blue-dark hover:underline flex items-center gap-1">
                Study plan <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
            <div className="paper-card p-2">
              {todayTasks.length > 0 ? (
                todayTasks.map((task) => <TaskRow key={task.id} task={task} onToggle={toggleTask} today={today} />)
              ) : (
                <EmptyState
                  icon={CalendarRange}
                  title={plans.length ? 'Nothing planned for today' : 'No study plan yet'}
                  description={
                    plans.length
                      ? 'Enjoy the break — or review some flashcards.'
                      : 'Add your exam date and Grace will plan your days for you.'
                  }
                  action={
                    !plans.length && docs.length > 0 ? (
                      <button
                        onClick={() => navigate('/plan')}
                        className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink bg-highlighter hover:bg-highlighter-dark px-3 py-2 rounded-lg"
                      >
                        <Plus className="w-4 h-4" /> Make a plan
                      </button>
                    ) : null
                  }
                />
              )}
            </div>
          </div>

          {/* Recent documents */}
          <div className="lg:col-span-2 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-display text-lg text-ink">Recent documents</h3>
              <button onClick={() => navigate('/documents')} className="text-sm font-medium text-chalk-blue-dark hover:underline flex items-center gap-1">
                View all <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
            {docs.length === 0 ? (
              <div className="paper-card p-5">
                <EmptyState
                  icon={FileText}
                  title="No documents yet"
                  description="Upload your first set of notes to chat with them and make flashcards, quizzes and a study plan."
                  action={
                    <button
                      onClick={() => navigate('/documents')}
                      className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink bg-highlighter hover:bg-highlighter-dark transition-colors px-3 py-2 rounded-lg"
                    >
                      <Upload className="w-4 h-4" strokeWidth={2.25} /> Upload notes
                    </button>
                  }
                />
              </div>
            ) : (
              <div className="space-y-2.5">
                {docs.slice(0, 5).map((doc) => (
                  <button
                    key={doc.id}
                    onClick={() => navigate('/chat', { state: { docId: doc.id } })}
                    className="w-full paper-card p-4 flex items-center gap-3.5 hover:border-pencil/30 transition-colors text-left"
                  >
                    <div className="w-9 h-9 rounded-lg bg-chalk-blue/15 text-chalk-blue-dark flex items-center justify-center shrink-0">
                      <FileText className="w-4.5 h-4.5" strokeWidth={2} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-ink truncate">{doc.title}</p>
                      <p className="text-xs text-pencil-soft">
                        {new Date(doc.upload_date).toLocaleDateString()} · {doc.pages} {doc.pages === 1 ? 'page' : 'pages'}
                      </p>
                    </div>
                    <ArrowRight className="w-4 h-4 text-pencil-soft shrink-0" />
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </PageLayout>
  )
}

export default Dashboard
