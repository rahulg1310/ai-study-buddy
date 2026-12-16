import { useCallback, useContext, useEffect, useState } from 'react'
import { Sparkles, RotateCcw, ThumbsUp, ThumbsDown, Layers, List, Play, Trash2, LoaderCircle, Upload } from 'lucide-react'
import api, { errorMessage } from '../api'
import PageLayout from '../components/PageLayout'
import EmptyState from '../ui/EmptyState'
import ErrorBanner from '../ui/ErrorBanner'
import Badge from '../ui/Badge'
import DocTabs from '../ui/DocTabs'
import { DocData } from '../context/DocumentsContext'
import useActiveDocument from '../hooks/useActiveDocument'

const STATUS_TONE = { new: 'blue', learning: 'coral', known: 'sage' }

/*
  How studying works (spaced repetition):
  - "I knew it"      -> the card moves up a box and comes back later (1, 3, 7, 14, 30 days)
  - "Still learning" -> the card goes back to box 0 and is shown again in this session
  Cards that are "due" are the ones whose review date has arrived.
*/
const Flashcards = () => {
  const { docs } = useContext(DocData)
  const [activeDocId, setActiveDocId] = useState(null)
  useActiveDocument(docs, activeDocId, setActiveDocId)

  const [cards, setCards] = useState([])
  const [loadedDocId, setLoadedDocId] = useState(null)
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState('')
  const [view, setView] = useState('study') // study | browse

  // study session
  const [queue, setQueue] = useState([]) // card ids still to review in this session
  const [sessionActive, setSessionActive] = useState(false)
  const [flipped, setFlipped] = useState(false)
  const [sessionStats, setSessionStats] = useState({ known: 0, learning: 0 })
  const [reviewing, setReviewing] = useState(false)

  // load the saved cards whenever the selected document changes
  useEffect(() => {
    if (!activeDocId) return
    let cancelled = false
    api
      .get(`/documents/${activeDocId}/flashcards`)
      .then((res) => !cancelled && setCards(res.data))
      .catch((err) => !cancelled && setError(errorMessage(err)))
      .finally(() => !cancelled && setLoadedDocId(activeDocId))
    return () => {
      cancelled = true
    }
  }, [activeDocId])

  const loading = Boolean(activeDocId) && loadedDocId !== activeDocId

  function selectDocument(doc) {
    if (doc.id === activeDocId) return
    setSessionActive(false)
    setError('')
    setCards([])
    setActiveDocId(doc.id)
  }

  const dueCards = cards.filter((c) => c.due)
  const counts = {
    new: cards.filter((c) => c.status === 'new').length,
    learning: cards.filter((c) => c.status === 'learning').length,
    known: cards.filter((c) => c.status === 'known').length,
  }

  function startSession(onlyDue = true) {
    const pool = onlyDue ? dueCards : cards
    if (pool.length === 0) return
    setQueue(pool.map((c) => c.id))
    setSessionStats({ known: 0, learning: 0 })
    setFlipped(false)
    setSessionActive(true)
    setView('study')
  }

  async function handleGenerate() {
    setGenerating(true)
    setError('')
    try {
      const res = await api.post(`/documents/${activeDocId}/flashcards`, { count: 5 })
      if (res.data.length === 0) {
        setError('No new flashcards could be made — this document may be fully covered.')
        return
      }
      setCards((prev) => [...prev, ...res.data])
      if (sessionActive) setQueue((prev) => [...prev, ...res.data.map((c) => c.id)])
    } catch (err) {
      setError(errorMessage(err, 'Could not generate flashcards. Please try again.'))
    } finally {
      setGenerating(false)
    }
  }

  const handleReview = useCallback(
    async (known) => {
      const cardId = queue[0]
      if (!cardId || reviewing) return
      setReviewing(true)
      try {
        const res = await api.post(`/flashcards/${cardId}/review`, { known })
        setCards((prev) => prev.map((c) => (c.id === cardId ? res.data : c)))
        setSessionStats((s) => (known ? { ...s, known: s.known + 1 } : { ...s, learning: s.learning + 1 }))
        // a card you didn't know goes to the back of the line
        setQueue((prev) => (known ? prev.slice(1) : [...prev.slice(1), cardId]))
        setFlipped(false)
      } catch (err) {
        setError(errorMessage(err))
      } finally {
        setReviewing(false)
      }
    },
    [queue, reviewing],
  )

  async function deleteCard(cardId) {
    try {
      await api.delete(`/flashcards/${cardId}`)
      setCards((prev) => prev.filter((c) => c.id !== cardId))
      setQueue((prev) => prev.filter((id) => id !== cardId))
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  // Keyboard: Space = flip, ← = still learning, → = I knew it
  useEffect(() => {
    if (!sessionActive || queue.length === 0) return
    function onKey(e) {
      if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return
      if (e.code === 'Space') {
        e.preventDefault()
        setFlipped((f) => !f)
      } else if (flipped && e.key === 'ArrowLeft') handleReview(false)
      else if (flipped && e.key === 'ArrowRight') handleReview(true)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [sessionActive, queue, flipped, handleReview])

  const currentCard = sessionActive ? cards.find((c) => c.id === queue[0]) : null
  const sessionDone = sessionActive && queue.length === 0

  const generateButton = (label = 'Generate 5 more') => (
    <button
      onClick={handleGenerate}
      disabled={generating || !activeDocId}
      className="inline-flex items-center gap-2 bg-highlighter hover:bg-highlighter-dark text-ink font-semibold px-4 py-2 rounded-lg text-sm disabled:opacity-60"
    >
      {generating ? <LoaderCircle className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
      {generating ? 'Generating…' : label}
    </button>
  )

  return (
    <PageLayout title="Flashcards">
      <div className="w-full max-w-4xl mx-auto px-4 sm:px-6 py-6 space-y-5">
        {docs.length === 0 ? (
          <EmptyState icon={Upload} title="No documents uploaded" description="Upload a document to generate flashcards." />
        ) : (
          <>
            <DocTabs docs={docs} activeId={activeDocId} onSelect={selectDocument} />
            <ErrorBanner message={error} onClose={() => setError('')} />

            {loading ? (
              <div className="flex justify-center py-20 text-pencil-soft">
                <LoaderCircle className="w-6 h-6 animate-spin" />
              </div>
            ) : cards.length === 0 ? (
              <EmptyState
                icon={Layers}
                title="No flashcards yet"
                description="Grace will write flashcards from this document. They're saved, so you can come back to them any time."
                action={generateButton('Generate flashcards')}
              />
            ) : sessionActive && !sessionDone && currentCard ? (
              /* ---------- studying ---------- */
              <div>
                <div className="flex items-center justify-between mb-4 text-sm">
                  <span className="text-pencil-soft">{queue.length} left in this session</span>
                  <div className="flex items-center gap-4">
                    <span className="flex items-center gap-1 text-sage-dark">
                      <ThumbsUp className="w-4 h-4" /> {sessionStats.known}
                    </span>
                    <span className="flex items-center gap-1 text-coral-dark">
                      <ThumbsDown className="w-4 h-4" /> {sessionStats.learning}
                    </span>
                    <button onClick={() => setSessionActive(false)} className="text-pencil-soft hover:text-ink underline">
                      End session
                    </button>
                  </div>
                </div>
                <button
                  onClick={() => setFlipped(!flipped)}
                  className={`w-full max-w-xl mx-auto min-h-[340px] rounded-3xl cursor-pointer transition-colors duration-300 px-8 sm:px-12 py-10 flex flex-col justify-center text-left ${
                    flipped ? 'bg-ink text-paper shadow-[var(--shadow-flip)]' : 'paper-card text-ink'
                  }`}
                >
                  <span className="flex items-center justify-between mb-6">
                    <span className="text-xs font-bold uppercase opacity-60">{flipped ? 'Answer' : 'Question'}</span>
                    <Badge tone={STATUS_TONE[currentCard.status]}>{currentCard.status}</Badge>
                  </span>
                  <span className="font-display text-xl sm:text-2xl leading-relaxed">
                    {flipped ? currentCard.answer : currentCard.question}
                  </span>
                  {!flipped && <span className="text-xs opacity-50 mt-8">Click or press Space to flip</span>}
                </button>
                {flipped && (
                  <div className="flex justify-center gap-3 mt-6">
                    <button
                      disabled={reviewing}
                      onClick={() => handleReview(false)}
                      className="inline-flex items-center gap-2 px-5 py-2.5 border border-coral/40 text-coral-dark rounded-lg font-medium hover:bg-coral/10 disabled:opacity-60"
                    >
                      <ThumbsDown className="w-4 h-4" /> Still learning <kbd className="text-[10px] opacity-60">←</kbd>
                    </button>
                    <button
                      disabled={reviewing}
                      onClick={() => handleReview(true)}
                      className="inline-flex items-center gap-2 px-5 py-2.5 bg-ink text-paper rounded-lg font-medium hover:bg-ink-light disabled:opacity-60"
                    >
                      <ThumbsUp className="w-4 h-4" /> I knew it <kbd className="text-[10px] opacity-60">→</kbd>
                    </button>
                  </div>
                )}
              </div>
            ) : sessionDone ? (
              /* ---------- session finished ---------- */
              <div className="paper-card p-8 text-center max-w-md mx-auto">
                <h2 className="font-display text-3xl text-ink mb-2">Session complete 🎉</h2>
                <p className="text-pencil-soft mb-6">
                  {sessionStats.known} answered right · {sessionStats.learning} to practise again
                </p>
                <div className="flex flex-wrap justify-center gap-3">
                  <button
                    onClick={() => startSession(false)}
                    className="inline-flex items-center gap-2 border border-paper-line px-4 py-2 rounded-lg text-sm font-medium hover:bg-paper"
                  >
                    <RotateCcw className="w-4 h-4" /> Study all cards again
                  </button>
                  {generateButton()}
                </div>
                <button onClick={() => setSessionActive(false)} className="mt-5 text-sm text-pencil-soft hover:text-ink underline">
                  Back to deck
                </button>
              </div>
            ) : (
              /* ---------- deck overview ---------- */
              <div className="space-y-5">
                <div className="paper-card p-5 flex flex-col sm:flex-row sm:items-center gap-5 justify-between">
                  <div>
                    <p className="font-display text-2xl text-ink">
                      {dueCards.length} {dueCards.length === 1 ? 'card' : 'cards'} due
                    </p>
                    <p className="text-sm text-pencil-soft mt-1">
                      {cards.length} total · {counts.new} new · {counts.learning} learning · {counts.known} known
                    </p>
                    <div className="flex h-2 rounded-full overflow-hidden bg-paper-line mt-3 w-full sm:w-72">
                      <div className="bg-sage" style={{ width: `${(counts.known / cards.length) * 100}%` }} />
                      <div className="bg-coral" style={{ width: `${(counts.learning / cards.length) * 100}%` }} />
                      <div className="bg-chalk-blue" style={{ width: `${(counts.new / cards.length) * 100}%` }} />
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {dueCards.length > 0 ? (
                      <button
                        onClick={() => startSession(true)}
                        className="inline-flex items-center gap-2 bg-ink text-paper px-4 py-2 rounded-lg text-sm font-semibold hover:bg-ink-light"
                      >
                        <Play className="w-4 h-4" /> Study due cards
                      </button>
                    ) : (
                      <button
                        onClick={() => startSession(false)}
                        className="inline-flex items-center gap-2 bg-ink text-paper px-4 py-2 rounded-lg text-sm font-semibold hover:bg-ink-light"
                      >
                        <RotateCcw className="w-4 h-4" /> Practise all anyway
                      </button>
                    )}
                    {generateButton()}
                  </div>
                </div>

                <div className="flex gap-2">
                  <button
                    onClick={() => setView(view === 'browse' ? 'study' : 'browse')}
                    className="inline-flex items-center gap-1.5 text-sm font-medium text-pencil-soft hover:text-ink"
                  >
                    <List className="w-4 h-4" /> {view === 'browse' ? 'Hide cards' : 'Browse all cards'}
                  </button>
                </div>
                {view === 'browse' && (
                  <div className="space-y-2">
                    {cards.map((card) => (
                      <div key={card.id} className="paper-card p-4 flex gap-4 items-start">
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-semibold text-ink">{card.question}</p>
                          <p className="text-sm text-pencil-soft mt-1">{card.answer}</p>
                        </div>
                        <Badge tone={STATUS_TONE[card.status]}>{card.status}</Badge>
                        <button onClick={() => deleteCard(card.id)} aria-label="Delete card" className="p-1 text-pencil-soft hover:text-coral-dark">
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </PageLayout>
  )
}

export default Flashcards
