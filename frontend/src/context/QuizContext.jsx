import { createContext, useCallback, useState } from 'react'
import api, { errorMessage } from '../api'

export const QuizData = createContext()

const QuizContext = ({ children }) => {
  const [quizzes, setQuizzes] = useState([])
  const [loadingQuizzes, setLoadingQuizzes] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [activeQuiz, setActiveQuiz] = useState(null)
  const [error, setError] = useState('')

  const fetchQuizzes = useCallback(async (docId) => {
    if (!docId) return
    setLoadingQuizzes(true)
    setError('')
    try {
      const res = await api.get(`/documents/${docId}/quizzes`)
      setQuizzes(res.data)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setLoadingQuizzes(false)
    }
  }, [])

  async function handleGenerateQuiz(docId) {
    if (!docId) return
    setGenerating(true)
    setError('')
    try {
      const res = await api.post(`/documents/${docId}/quizzes`)
      setQuizzes((prev) => [...prev, res.data])
      return res.data
    } catch (err) {
      setError(errorMessage(err, 'Failed to generate quiz. Please try again.'))
    } finally {
      setGenerating(false)
    }
  }

  // Saves a finished attempt; the backend calculates the score
  async function submitAttempt(quizId, answers) {
    const res = await api.post(`/quizzes/${quizId}/attempts`, { answers })
    const attempt = res.data
    setQuizzes((prev) =>
      prev.map((quiz) => {
        if (quiz.id !== quizId) return quiz
        const best =
          !quiz.best_score || attempt.percentage > quiz.best_score.percentage ? attempt : quiz.best_score
        return { ...quiz, attempt_count: quiz.attempt_count + 1, best_score: best, last_score: attempt }
      }),
    )
    return attempt
  }

  async function deleteQuiz(quizId) {
    await api.delete(`/quizzes/${quizId}`)
    setQuizzes((prev) => prev.filter((quiz) => quiz.id !== quizId))
  }

  return (
    <QuizData.Provider
      value={{
        quizzes,
        setQuizzes,
        loadingQuizzes,
        generating,
        activeQuiz,
        setActiveQuiz,
        error,
        setError,
        fetchQuizzes,
        handleGenerateQuiz,
        submitAttempt,
        deleteQuiz,
      }}
    >
      {children}
    </QuizData.Provider>
  )
}

export default QuizContext
