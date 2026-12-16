import { useContext, useEffect, useState } from "react";
import {
  Upload,
  Sparkles,
  RotateCcw,
  CheckCircle2,
  XCircle,
  Award,
  ArrowLeft,
  ArrowRight,
  Trash2,
  Trophy,
} from "lucide-react";
import Sidebar from "../components/Sidebar";
import PageLayout from "../components/PageLayout";
import EmptyState from "../ui/EmptyState";
import ErrorBanner from "../ui/ErrorBanner";
import Badge from "../ui/Badge";
import DocTabs from "../ui/DocTabs";
import { DocData } from "../context/DocumentsContext";
import { QuizData } from "../context/QuizContext";
import LoadModal from "../components/LoadModal";
import useActiveDocument from "../hooks/useActiveDocument";
import { errorMessage } from "../api";

function scoreTone(percentage) {
  if (percentage >= 80) return "sage";
  if (percentage >= 50) return "highlight";
  return "coral";
}

const Quizzes = () => {
  const { docs } = useContext(DocData);
  const {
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
  } = useContext(QuizData);

  const [activeDocId, setActiveDocId] = useState(null);
  useActiveDocument(docs, activeDocId, setActiveDocId);

  // Active quiz playing state
  const [currentQuestion, setCurrentQuestion] = useState(0);
  const [selectedOption, setSelectedOption] = useState(null);
  const [isSubmitted, setIsSubmitted] = useState(false);
  const [score, setScore] = useState(0);
  const [answers, setAnswers] = useState([]);
  const [quizFinished, setQuizFinished] = useState(false);
  const [savedAttempt, setSavedAttempt] = useState(null);
  const [saveError, setSaveError] = useState("");

  useEffect(() => {
    if (!activeDocId) return;
    setQuizzes([]);
    setActiveQuiz(null);
    fetchQuizzes(activeDocId);
  }, [activeDocId, fetchQuizzes, setQuizzes, setActiveQuiz]);

  function resetPlayState() {
    setCurrentQuestion(0);
    setScore(0);
    setAnswers([]);
    setSelectedOption(null);
    setIsSubmitted(false);
    setQuizFinished(false);
    setSavedAttempt(null);
    setSaveError("");
  }

  function startQuiz(quiz) {
    setActiveQuiz(quiz);
    resetPlayState();
  }

  function handleSelectOption(index) {
    if (isSubmitted) return;
    setSelectedOption(index);
  }

  function handleSubmitAnswer() {
    if (selectedOption === null || !activeQuiz) return;
    setIsSubmitted(true);
    setAnswers((prev) => [...prev, selectedOption]);
    if (selectedOption === activeQuiz.questions[currentQuestion].correct_answer) {
      setScore((prev) => prev + 1);
    }
  }

  async function finishQuiz() {
    setQuizFinished(true);
    try {
      // the backend checks the answers and saves the score for Analytics
      const attempt = await submitAttempt(activeQuiz.id, answers);
      setSavedAttempt(attempt);
    } catch (err) {
      setSaveError(errorMessage(err, "Your score couldn't be saved."));
    }
  }

  function handleNextQuestion() {
    if (!activeQuiz) return;
    if (currentQuestion + 1 < activeQuiz.questions.length) {
      setCurrentQuestion((prev) => prev + 1);
      setSelectedOption(null);
      setIsSubmitted(false);
    } else {
      finishQuiz();
    }
  }

  function restartCurrentQuiz() {
    resetPlayState();
  }

  function exitQuiz() {
    setActiveQuiz(null);
    resetPlayState();
  }

  async function handleDelete(quiz) {
    if (!window.confirm(`Delete "${quiz.title}" and its scores?`)) return;
    try {
      await deleteQuiz(quiz.id);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  // Active Quiz View (when taking a specific quiz)
  if (activeQuiz) {
    const questions = activeQuiz.questions || [];
    const activeQ = questions[currentQuestion];

    if (quizFinished) {
      const percentage = questions.length > 0 ? Math.round((score / questions.length) * 100) : 0;
      return (
        <div className="min-h-screen flex bg-paper">
          <Sidebar />
          <div className="flex-1 flex items-center justify-center p-6">
            <div className="text-center max-w-md w-full paper-card p-8 rounded-3xl">
              <div className="w-16 h-16 bg-highlighter/30 text-ink rounded-full flex items-center justify-center mx-auto mb-4">
                <Award className="w-8 h-8" />
              </div>
              <h1 className="font-display text-3xl mb-2 text-ink">
                Quiz Complete! 🎉
              </h1>
              <p className="text-pencil-soft mb-6">
                Here is how you performed on this quiz
              </p>
              <div className="bg-paper p-4 rounded-2xl border border-paper-line mb-6">
                <p className="text-4xl font-display text-ink mb-1">
                  {score} / {questions.length}
                </p>
                <p className="text-sm font-semibold text-pencil">
                  {percentage}% Score
                </p>
                <p className="text-xs text-pencil-soft mt-2">
                  {savedAttempt
                    ? "Saved — see your progress in Analytics"
                    : saveError || "Saving your score…"}
                </p>
              </div>
              <div className="flex flex-col gap-3">
                <button
                  onClick={restartCurrentQuiz}
                  className="w-full inline-flex items-center justify-center gap-2 border border-paper-line px-5 py-3 rounded-xl hover:bg-white transition-colors text-ink font-medium"
                >
                  <RotateCcw className="w-4 h-4" />
                  Retake Quiz
                </button>
                <button
                  onClick={exitQuiz}
                  className="w-full inline-flex items-center justify-center gap-2 bg-highlighter hover:bg-highlighter-dark px-5 py-3 rounded-xl font-medium text-ink transition-colors"
                >
                  Back to Quizzes List
                </button>
              </div>
            </div>
          </div>
        </div>
      );
    }

    return (
      <div className="min-h-screen flex bg-paper">
        <Sidebar />
        <div className="flex-1 flex flex-col">
          <header className="flex items-center justify-between px-6 h-16 border-b border-paper-line bg-paper">
            <button
              onClick={exitQuiz}
              className="inline-flex items-center gap-2 text-sm font-medium text-pencil-soft hover:text-ink transition-colors"
            >
              <ArrowLeft className="w-4 h-4" />
              Back to Quizzes
            </button>
            <h1 className="font-display text-lg text-ink truncate max-w-xs sm:max-w-md">
              {activeQuiz.title}
            </h1>
          </header>

          <div className="p-4 sm:p-6 max-w-3xl mx-auto w-full flex-1">
            {activeQ && (
              <div className="space-y-6">
                {/* Progress Header */}
                <div className="flex items-center justify-between text-sm text-pencil-soft font-medium">
                  <span>
                    Question {currentQuestion + 1} of {questions.length}
                  </span>
                  <span className="bg-white border border-paper-line px-3 py-1 rounded-full text-ink">
                    Score: {score}
                  </span>
                </div>

                {/* Question Card */}
                <div className="paper-card rounded-3xl p-6 sm:p-8">
                  <h2 className="font-display text-xl sm:text-2xl text-ink leading-relaxed mb-6">
                    {activeQ.question}
                  </h2>

                  {/* Options */}
                  <div className="space-y-3">
                    {activeQ.options.map((option, idx) => {
                      let optionStyle =
                        "bg-white border border-paper-line text-ink hover:border-ink/40";
                      if (isSubmitted) {
                        if (idx === activeQ.correct_answer) {
                          optionStyle =
                            "bg-green-50 border-2 border-green-500 text-green-900 font-semibold";
                        } else if (
                          idx === selectedOption &&
                          idx !== activeQ.correct_answer
                        ) {
                          optionStyle =
                            "bg-red-50 border-2 border-red-400 text-red-900 font-semibold";
                        } else {
                          optionStyle =
                            "bg-gray-50 border border-paper-line text-pencil-soft opacity-60";
                        }
                      } else if (idx === selectedOption) {
                        optionStyle =
                          "border-2 border-ink bg-highlighter/20 text-ink font-semibold";
                      }

                      return (
                        <button
                          key={idx}
                          onClick={() => handleSelectOption(idx)}
                          disabled={isSubmitted}
                          className={`w-full text-left p-4 rounded-2xl transition-all flex items-center justify-between gap-4 ${optionStyle}`}
                        >
                          <div className="flex items-center gap-3">
                            <span className="w-7 h-7 rounded-full border border-paper-line bg-paper flex items-center justify-center text-xs font-bold shrink-0">
                              {String.fromCharCode(65 + idx)}
                            </span>
                            <span className="text-base">{option}</span>
                          </div>
                          {isSubmitted && idx === activeQ.correct_answer && (
                            <CheckCircle2 className="w-5 h-5 text-green-600 shrink-0" />
                          )}
                          {isSubmitted &&
                            idx === selectedOption &&
                            idx !== activeQ.correct_answer && (
                              <XCircle className="w-5 h-5 text-red-500 shrink-0" />
                            )}
                        </button>
                      );
                    })}
                  </div>

                  {/* Explanation */}
                  {isSubmitted && activeQ.explanation && (
                    <div className="mt-6 p-4 rounded-2xl bg-paper border border-paper-line text-sm text-pencil-soft">
                      <p className="font-bold text-ink mb-1">Explanation:</p>
                      <p>{activeQ.explanation}</p>
                    </div>
                  )}

                  {/* Action Button */}
                  <div className="mt-6 flex justify-end">
                    {!isSubmitted ? (
                      <button
                        onClick={handleSubmitAnswer}
                        disabled={selectedOption === null}
                        className="bg-ink text-paper px-6 py-2.5 rounded-xl font-medium disabled:opacity-50 transition-opacity"
                      >
                        Submit Answer
                      </button>
                    ) : (
                      <button
                        onClick={handleNextQuestion}
                        className="bg-highlighter text-ink hover:bg-highlighter-dark px-6 py-2.5 rounded-xl font-medium transition-colors"
                      >
                        {currentQuestion + 1 < questions.length
                          ? "Next Question →"
                          : "View Results 🎉"}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  // Quiz List View for active document
  return (
    <PageLayout title="Quizzes">
      <div className="p-4 sm:p-6 max-w-4xl mx-auto w-full flex-1 space-y-5">
        {docs.length === 0 ? (
          <EmptyState icon={Upload} title="No documents uploaded" description="Upload a document to generate quiz questions." />
        ) : (
          <>
            <DocTabs docs={docs} activeId={activeDocId} onSelect={(doc) => setActiveDocId(doc.id)} />
            <ErrorBanner message={error} onClose={() => setError("")} />

            {loadingQuizzes ? (
              <div className="text-center py-20 text-pencil-soft">Loading quizzes...</div>
            ) : quizzes.length === 0 ? (
              <EmptyState
                icon={Sparkles}
                title="No quiz yet for this document"
                description="Generate a short multiple-choice quiz with explanations, built from your notes."
                action={
                  <button
                    onClick={() => handleGenerateQuiz(activeDocId)}
                    disabled={generating}
                    className="inline-flex items-center gap-2 bg-highlighter hover:bg-highlighter-dark text-ink font-semibold px-6 py-3 rounded-xl shadow-sm transition-all text-sm"
                  >
                    <Sparkles className="w-4 h-4" />
                    {generating ? "Generating quiz..." : "Generate quiz"}
                  </button>
                }
              />
            ) : (
              <div className="space-y-3">
                {quizzes.map((quiz) => (
                  <div key={quiz.id} className="paper-card p-5 flex flex-col sm:flex-row sm:items-center gap-4 justify-between">
                    <div className="min-w-0">
                      <h3 className="font-display text-lg text-ink truncate">{quiz.title}</h3>
                      <div className="flex flex-wrap items-center gap-2 mt-1.5 text-xs text-pencil-soft">
                        <span>
                          {(quiz.questions || []).length} {(quiz.questions || []).length === 1 ? "question" : "questions"}
                        </span>
                        <span>·</span>
                        {quiz.attempt_count > 0 ? (
                          <>
                            <span>
                              taken {quiz.attempt_count} {quiz.attempt_count === 1 ? "time" : "times"}
                            </span>
                            <Badge tone={scoreTone(quiz.best_score.percentage)}>
                              <Trophy className="w-3 h-3" /> best {quiz.best_score.percentage}%
                            </Badge>
                          </>
                        ) : (
                          <span>not taken yet</span>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <button
                        onClick={() => handleDelete(quiz)}
                        aria-label="Delete quiz"
                        className="p-2 rounded-lg text-pencil-soft hover:text-coral-dark hover:bg-coral/10"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => startQuiz(quiz)}
                        className="bg-highlighter hover:bg-highlighter-dark text-ink font-semibold px-5 py-2.5 rounded-xl inline-flex items-center gap-1 text-sm transition-colors"
                      >
                        {quiz.attempt_count > 0 ? "Retake" : "Start"} <ArrowRight className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                ))}

                <div className="pt-2">
                  <button
                    onClick={() => handleGenerateQuiz(activeDocId)}
                    disabled={generating}
                    className="inline-flex items-center gap-2 text-pencil-soft hover:text-ink font-medium text-sm px-2 py-1.5 transition-colors"
                  >
                    <Sparkles className="w-4 h-4" />
                    {generating ? "Generating another quiz..." : "Generate another quiz"}
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
      {generating && <LoadModal />}
    </PageLayout>
  );
};

export default Quizzes;
