import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { BarChart3, Flame, Layers, Target, MessageSquare, LoaderCircle, TrendingDown, Clock } from 'lucide-react'
import api, { errorMessage, localToday } from '../api'
import PageLayout from '../components/PageLayout'
import StatsCard from '../components/StatsCard'
import EmptyState from '../ui/EmptyState'
import ErrorBanner from '../ui/ErrorBanner'

const ACTIVITY_KINDS = [
  { key: 'questions', label: 'Questions asked', color: 'bg-chalk-blue' },
  { key: 'cards_reviewed', label: 'Cards reviewed', color: 'bg-sage' },
  { key: 'quizzes_taken', label: 'Quizzes taken', color: 'bg-highlighter' },
  { key: 'tasks_completed', label: 'Plan tasks done', color: 'bg-coral' },
]

function shortDate(iso) {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
}

// Stacked bars: one column per day, one colour per kind of activity
const ActivityChart = ({ activity }) => {
  const totals = activity.map((day) => ACTIVITY_KINDS.reduce((sum, k) => sum + day[k.key], 0))
  const max = Math.max(1, ...totals)
  return (
    <div>
      <div className="flex items-end gap-1.5 sm:gap-2 h-40">
        {activity.map((day, i) => (
          <div key={day.date} className="flex-1 h-full flex flex-col justify-end group relative">
            <div className="absolute -top-1 left-1/2 -translate-x-1/2 -translate-y-full hidden group-hover:block z-10 whitespace-nowrap rounded-md bg-ink text-paper text-[11px] px-2 py-1">
              {shortDate(day.date)}: {totals[i]} {totals[i] === 1 ? 'activity' : 'activities'}
            </div>
            <div className="flex flex-col-reverse rounded-t-md overflow-hidden" style={{ height: `${(totals[i] / max) * 100}%` }}>
              {ACTIVITY_KINDS.map((k) =>
                day[k.key] > 0 ? <div key={k.key} className={k.color} style={{ flexGrow: day[k.key] }} /> : null,
              )}
            </div>
            {totals[i] === 0 && <div className="h-1 rounded bg-paper-line" />}
          </div>
        ))}
      </div>
      <div className="flex gap-1.5 sm:gap-2 mt-2">
        {activity.map((day, i) => (
          <span key={day.date} className="flex-1 text-center text-[10px] text-pencil-soft">
            {i % 2 === 1 ? new Date(`${day.date}T00:00:00`).getDate() : ''}
          </span>
        ))}
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1 mt-3">
        {ACTIVITY_KINDS.map((k) => (
          <span key={k.key} className="inline-flex items-center gap-1.5 text-xs text-pencil-soft">
            <span className={`w-2.5 h-2.5 rounded-sm ${k.color}`} /> {k.label}
          </span>
        ))}
      </div>
    </div>
  )
}

const ScoreChart = ({ scores }) => (
  <div className="flex items-end gap-2 h-40">
    {scores.map((s, i) => (
      <div key={i} className="flex-1 h-full flex flex-col justify-end items-center group relative">
        <div className="absolute -top-1 left-1/2 -translate-x-1/2 -translate-y-full hidden group-hover:block z-10 whitespace-nowrap rounded-md bg-ink text-paper text-[11px] px-2 py-1">
          {s.document_title}: {s.score}/{s.total} on {shortDate(s.date)}
        </div>
        <span className="text-[10px] text-pencil-soft mb-1">{s.percentage}%</span>
        <div
          className={`w-full max-w-10 rounded-t-md ${s.percentage >= 80 ? 'bg-sage' : s.percentage >= 50 ? 'bg-highlighter' : 'bg-coral'}`}
          style={{ height: `${Math.max(3, s.percentage)}%` }}
        />
      </div>
    ))}
  </div>
)

const Analytics = () => {
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .get('/analytics', { params: { today: localToday(), tz_offset: new Date().getTimezoneOffset() } })
      .then((res) => setData(res.data))
      .catch((err) => setError(errorMessage(err)))
  }, [])

  if (!data) {
    return (
      <PageLayout title="Analytics">
        <div className="w-full max-w-6xl mx-auto px-4 sm:px-6 py-6">
          {error ? (
            <ErrorBanner message={error} />
          ) : (
            <div className="flex justify-center py-20 text-pencil-soft">
              <LoaderCircle className="w-6 h-6 animate-spin" />
            </div>
          )}
        </div>
      </PageLayout>
    )
  }

  const { totals, streak, activity, recent_scores: scores, per_document: perDoc, weakest_document: weakest } = data
  const nothingYet = totals.cards_reviewed + totals.quiz_attempts + totals.questions_asked + totals.tasks_completed === 0

  return (
    <PageLayout title="Analytics">
      <div className="w-full max-w-6xl mx-auto px-4 sm:px-6 py-6 space-y-6">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <StatsCard
            icon={Flame}
            tone="coral"
            value={`${streak.current} ${streak.current === 1 ? 'day' : 'days'}`}
            label={`Study streak · best ${streak.longest}`}
          />
          <StatsCard
            icon={Target}
            tone="highlight"
            value={totals.average_score === null ? '—' : `${totals.average_score}%`}
            label={`Average quiz score · ${totals.quiz_attempts} taken`}
          />
          <StatsCard
            icon={Layers}
            tone="sage"
            value={`${totals.flashcards_known}/${totals.flashcards}`}
            label={`Flashcards known · ${totals.flashcards_due} due`}
          />
          <StatsCard icon={MessageSquare} tone="blue" value={totals.questions_asked} label="Questions asked" />
        </div>

        {nothingYet ? (
          <div className="paper-card">
            <EmptyState
              icon={BarChart3}
              title="No study activity yet"
              description="Take a quiz, review some flashcards or ask Grace a question — your progress will show up here."
            />
          </div>
        ) : (
          <>
            {weakest && weakest.average_score < 80 && (
              <div className="paper-card p-4 flex flex-col sm:flex-row sm:items-center gap-3 justify-between">
                <p className="flex items-center gap-2.5 text-sm text-pencil">
                  <span className="w-8 h-8 rounded-lg bg-coral/15 text-coral-dark flex items-center justify-center shrink-0">
                    <TrendingDown className="w-4 h-4" />
                  </span>
                  <span>
                    Focus area: <strong className="text-ink">{weakest.title}</strong> — your average quiz score there is{' '}
                    {weakest.average_score}%.
                  </span>
                </p>
                <button
                  onClick={() => navigate('/quizzes', { state: { docId: weakest.document_id } })}
                  className="shrink-0 text-sm font-semibold bg-highlighter hover:bg-highlighter-dark text-ink px-3 py-1.5 rounded-lg"
                >
                  Practise now
                </button>
              </div>
            )}

            <div className="grid lg:grid-cols-2 gap-4">
              <div className="paper-card p-5">
                <h3 className="font-display text-lg text-ink mb-1">Last 14 days</h3>
                <p className="text-xs text-pencil-soft mb-5">
                  {streak.active_today ? "You've studied today — nice." : 'Nothing logged today yet.'}
                </p>
                <ActivityChart activity={activity} />
              </div>
              <div className="paper-card p-5">
                <h3 className="font-display text-lg text-ink mb-1">Recent quiz scores</h3>
                <p className="text-xs text-pencil-soft mb-5">
                  {scores.length === 1 ? 'Your first attempt' : `Your last ${scores.length} attempts, oldest first`}
                </p>
                {scores.length === 0 ? (
                  <p className="text-sm text-pencil-soft py-12 text-center">No quizzes taken yet.</p>
                ) : (
                  <ScoreChart scores={scores} />
                )}
              </div>
            </div>
          </>
        )}

        {perDoc.length > 0 && (
          <div className="paper-card p-5 overflow-x-auto">
            <h3 className="font-display text-lg text-ink mb-4">By document</h3>
            <table className="w-full text-sm min-w-[520px]">
              <thead>
                <tr className="text-left text-xs text-pencil-soft border-b border-paper-line">
                  <th className="pb-2 font-medium">Document</th>
                  <th className="pb-2 font-medium">Flashcards known</th>
                  <th className="pb-2 font-medium">Quiz average</th>
                  <th className="pb-2 font-medium text-right">Questions</th>
                </tr>
              </thead>
              <tbody>
                {perDoc.map((d) => (
                  <tr key={d.document_id} className="border-b border-paper-line/60 last:border-0">
                    <td className="py-3 pr-3 text-ink font-medium max-w-56 truncate">{d.title}</td>
                    <td className="py-3 pr-3">
                      <div className="flex items-center gap-2">
                        <div className="w-24 h-1.5 rounded-full bg-paper-line overflow-hidden">
                          <div className="h-full bg-sage" style={{ width: d.flashcards ? `${(d.flashcards_known / d.flashcards) * 100}%` : 0 }} />
                        </div>
                        <span className="text-xs text-pencil-soft">
                          {d.flashcards_known}/{d.flashcards}
                        </span>
                      </div>
                    </td>
                    <td className="py-3 pr-3 text-pencil">
                      {d.average_score === null ? '—' : `${d.average_score}%`}
                      {d.quiz_attempts > 0 && <span className="text-xs text-pencil-soft"> ({d.quiz_attempts})</span>}
                    </td>
                    <td className="py-3 text-right text-pencil">{d.questions_asked}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {totals.tasks_completed > 0 && (
          <p className="flex items-center gap-2 text-sm text-pencil-soft">
            <Clock className="w-4 h-4" /> {totals.tasks_completed} study plan {totals.tasks_completed === 1 ? 'task' : 'tasks'} completed (about{' '}
            {totals.study_minutes} minutes).
          </p>
        )}
      </div>
    </PageLayout>
  )
}

export default Analytics
