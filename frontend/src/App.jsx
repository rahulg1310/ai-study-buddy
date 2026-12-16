import { useContext } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { UserData } from './context/UserContext'
import Landing from './pages/Landing'
import Signin from './pages/Signin'
import Signup from './pages/Signup'
import Dashboard from './pages/Dashboard'
import Documents from './pages/Documents'
import Chat from './pages/Chat'
import Flashcards from './pages/Flashcards'
import Quizzes from './pages/Quizzes'
import Studyplan from './pages/Studyplan'
import Analytics from './pages/Analytics'
import Profile from './pages/Profile'

// Pages inside the app need a logged-in user
const Protected = ({ children }) => {
  const { user } = useContext(UserData)
  return user ? children : <Navigate to="/signin" replace />
}

// Sign in / sign up pages are pointless if already logged in
const GuestOnly = ({ children }) => {
  const { user } = useContext(UserData)
  return user ? <Navigate to="/dashboard" replace /> : children
}

const App = () => {
  return (
    <Routes>
      <Route path="/" element={<GuestOnly><Landing /></GuestOnly>} />
      <Route path="/signin" element={<GuestOnly><Signin /></GuestOnly>} />
      <Route path="/signup" element={<GuestOnly><Signup /></GuestOnly>} />
      <Route path="/dashboard" element={<Protected><Dashboard /></Protected>} />
      <Route path="/documents" element={<Protected><Documents /></Protected>} />
      <Route path="/chat" element={<Protected><Chat /></Protected>} />
      <Route path="/flashcards" element={<Protected><Flashcards /></Protected>} />
      <Route path="/quizzes" element={<Protected><Quizzes /></Protected>} />
      <Route path="/plan" element={<Protected><Studyplan /></Protected>} />
      <Route path="/analytics" element={<Protected><Analytics /></Protected>} />
      <Route path="/profile" element={<Protected><Profile /></Protected>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
