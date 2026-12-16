import { useContext, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { FileText, Layers, ListChecks, CalendarRange, LoaderCircle, LogOut, CheckCircle2 } from 'lucide-react'
import api, { errorMessage } from '../api'
import PageLayout from '../components/PageLayout'
import Modal from '../components/Modal'
import StatsCard from '../components/StatsCard'
import ErrorBanner from '../ui/ErrorBanner'
import { UserData } from '../context/UserContext'

const inputClass =
  'w-full px-3 py-2.5 rounded-lg border border-pencil/25 bg-paper-card text-sm text-ink outline-none focus:border-chalk-blue-dark disabled:opacity-60'

const Section = ({ title, description, children }) => (
  <div className="paper-card p-5 sm:p-6">
    <h2 className="font-display text-lg text-ink">{title}</h2>
    {description && <p className="text-sm text-pencil-soft mt-0.5 mb-4">{description}</p>}
    {children}
  </div>
)

const Profile = () => {
  const { user, setUser, logout } = useContext(UserData)
  const navigate = useNavigate()
  const [me, setMe] = useState(null)
  const [error, setError] = useState('')

  const [name, setName] = useState(user?.name || '')
  const [nameMsg, setNameMsg] = useState('')
  const [savingName, setSavingName] = useState(false)

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [passwordError, setPasswordError] = useState('')
  const [passwordMsg, setPasswordMsg] = useState('')
  const [savingPassword, setSavingPassword] = useState(false)

  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deleteText, setDeleteText] = useState('')
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  useEffect(() => {
    api
      .get('/me')
      .then((res) => setMe(res.data))
      .catch((err) => setError(errorMessage(err)))
  }, [])

  const isGoogleOnly = me?.auth_provider === 'google'

  async function saveName(e) {
    e.preventDefault()
    setNameMsg('')
    if (!name.trim()) return setError('Name cannot be empty.')
    setSavingName(true)
    try {
      const res = await api.put('/me', { name: name.trim() })
      setUser({ ...user, ...res.data })
      setMe((m) => ({ ...m, name: res.data.name }))
      setNameMsg('Saved')
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setSavingName(false)
    }
  }

  async function savePassword(e) {
    e.preventDefault()
    setPasswordError('')
    setPasswordMsg('')
    if (newPassword.length < 8) return setPasswordError('The new password needs at least 8 characters.')
    if (newPassword !== confirmPassword) return setPasswordError("The two new passwords don't match.")
    setSavingPassword(true)
    try {
      await api.put('/me/password', { current_password: currentPassword, new_password: newPassword })
      setPasswordMsg(isGoogleOnly ? 'Password set — you can now also sign in with your email.' : 'Password updated')
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
      setMe((m) => ({ ...m, auth_provider: 'email' }))
    } catch (err) {
      setPasswordError(errorMessage(err))
    } finally {
      setSavingPassword(false)
    }
  }

  async function deleteAccount() {
    setDeleting(true)
    setDeleteError('')
    try {
      await api.delete('/me', { data: { confirm: deleteText } })
      logout()
      navigate('/')
    } catch (err) {
      setDeleteError(errorMessage(err))
      setDeleting(false)
    }
  }

  const stats = me?.stats

  return (
    <PageLayout title="Profile" actions={null}>
      <div className="w-full max-w-3xl mx-auto px-4 sm:px-6 py-6 space-y-5">
        <ErrorBanner message={error} onClose={() => setError('')} />

        <div className="flex items-center gap-4">
          <div className="w-14 h-14 rounded-full bg-highlighter text-ink flex items-center justify-center font-display text-2xl shrink-0">
            {(me?.name || user?.name || '?').charAt(0).toUpperCase()}
          </div>
          <div className="min-w-0">
            <h2 className="font-display text-2xl text-ink truncate">{me?.name || user?.name}</h2>
            <p className="text-sm text-pencil-soft truncate">
              {me?.email || user?.email}
              {me?.created_at && ` · member since ${new Date(me.created_at).toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}`}
            </p>
          </div>
        </div>

        {stats ? (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <StatsCard icon={FileText} tone="blue" value={stats.documents} label="Documents" />
            <StatsCard icon={Layers} tone="sage" value={stats.flashcards} label="Flashcards" />
            <StatsCard icon={ListChecks} tone="highlight" value={stats.quiz_attempts} label="Quizzes taken" />
            <StatsCard icon={CalendarRange} tone="coral" value={stats.study_plans} label="Study plans" />
          </div>
        ) : (
          !error && (
            <div className="flex justify-center py-6 text-pencil-soft">
              <LoaderCircle className="w-5 h-5 animate-spin" />
            </div>
          )
        )}

        <Section title="Your details">
          <form onSubmit={saveName} className="space-y-4 mt-4">
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="name" className="block text-sm font-medium text-ink mb-1.5">
                  Name
                </label>
                <input id="name" value={name} onChange={(e) => { setName(e.target.value); setNameMsg('') }} className={inputClass} />
              </div>
              <div>
                <label htmlFor="email" className="block text-sm font-medium text-ink mb-1.5">
                  Email
                </label>
                <input id="email" value={me?.email || user?.email || ''} disabled className={inputClass} />
              </div>
            </div>
            <div className="flex items-center gap-3">
              <button
                type="submit"
                disabled={savingName || name.trim() === (me?.name ?? user?.name)}
                className="px-4 py-2 rounded-lg bg-ink text-paper text-sm font-semibold disabled:opacity-50"
              >
                {savingName ? 'Saving…' : 'Save'}
              </button>
              {nameMsg && (
                <span className="inline-flex items-center gap-1 text-sm text-sage-dark">
                  <CheckCircle2 className="w-4 h-4" /> {nameMsg}
                </span>
              )}
            </div>
          </form>
        </Section>

        <Section
          title={isGoogleOnly ? 'Set a password' : 'Change password'}
          description={
            isGoogleOnly
              ? 'You signed up with Google. Set a password if you also want to sign in with your email.'
              : 'Use at least 8 characters.'
          }
        >
          <form onSubmit={savePassword} className="space-y-4">
            {!isGoogleOnly && (
              <div>
                <label htmlFor="current" className="block text-sm font-medium text-ink mb-1.5">
                  Current password
                </label>
                <input
                  id="current"
                  type="password"
                  autoComplete="current-password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  className={inputClass}
                />
              </div>
            )}
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="new" className="block text-sm font-medium text-ink mb-1.5">
                  New password
                </label>
                <input id="new" type="password" autoComplete="new-password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className={inputClass} />
              </div>
              <div>
                <label htmlFor="confirm" className="block text-sm font-medium text-ink mb-1.5">
                  Confirm new password
                </label>
                <input id="confirm" type="password" autoComplete="new-password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} className={inputClass} />
              </div>
            </div>
            <ErrorBanner message={passwordError} />
            <div className="flex items-center gap-3">
              <button
                type="submit"
                disabled={savingPassword || !newPassword}
                className="px-4 py-2 rounded-lg bg-ink text-paper text-sm font-semibold disabled:opacity-50"
              >
                {savingPassword ? 'Saving…' : isGoogleOnly ? 'Set password' : 'Update password'}
              </button>
              {passwordMsg && (
                <span className="inline-flex items-center gap-1 text-sm text-sage-dark">
                  <CheckCircle2 className="w-4 h-4" /> {passwordMsg}
                </span>
              )}
            </div>
          </form>
        </Section>

        <Section title="Account">
          <div className="flex flex-wrap gap-3 mt-3">
            <button
              onClick={() => {
                logout()
                navigate('/signin', { replace: true })
              }}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-paper-line text-sm font-medium hover:bg-paper-line/50"
            >
              <LogOut className="w-4 h-4" /> Log out
            </button>
            <button
              onClick={() => setDeleteOpen(true)}
              className="px-4 py-2 rounded-lg border border-coral/40 text-coral-dark text-sm font-medium hover:bg-coral/10"
            >
              Delete account
            </button>
          </div>
        </Section>
      </div>

      <Modal open={deleteOpen} onClose={() => !deleting && setDeleteOpen(false)} title="Delete your account?">
        <p className="text-sm text-pencil-soft mb-4">
          This permanently deletes your account, documents, flashcards, quizzes, scores, chats and study plans. Type{' '}
          <strong className="text-ink">DELETE</strong> to confirm.
        </p>
        <input value={deleteText} onChange={(e) => setDeleteText(e.target.value)} placeholder="DELETE" className={`${inputClass} mb-4`} />
        <ErrorBanner message={deleteError} />
        <div className="flex gap-3 justify-end mt-4">
          <button onClick={() => setDeleteOpen(false)} className="px-4 py-2 rounded-lg border border-paper-line text-sm font-medium hover:bg-paper-line/50">
            Cancel
          </button>
          <button
            disabled={deleteText !== 'DELETE' || deleting}
            onClick={deleteAccount}
            className="px-4 py-2 rounded-lg bg-coral text-white text-sm font-semibold hover:bg-coral-dark disabled:opacity-50"
          >
            {deleting ? 'Deleting…' : 'Delete forever'}
          </button>
        </div>
      </Modal>
    </PageLayout>
  )
}

export default Profile
