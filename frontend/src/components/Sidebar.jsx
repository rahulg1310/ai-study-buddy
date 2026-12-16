import { useContext } from 'react'
import { BookOpen, LogOut } from 'lucide-react'
import { useLocation, useNavigate } from 'react-router-dom'
import { navItems } from './navConfig'
import { UserData } from '../context/UserContext'

// On small screens the sidebar shrinks to icons only
const Sidebar = () => {
  const { user, logout } = useContext(UserData)
  const navigate = useNavigate()
  const location = useLocation()
  const initial = (user?.name || '?').trim().charAt(0).toUpperCase()

  return (
    <div className="flex h-screen w-16 lg:w-68 shrink-0 flex-col bg-ink text-paper sticky top-0">
      <div className="flex items-center justify-center lg:justify-start gap-2 px-3 lg:px-6 pt-6 pb-5">
        <div className="flex items-center justify-center w-8 h-8 rounded-md bg-highlighter text-ink shrink-0">
          <BookOpen className="w-4.5 h-4.5" strokeWidth={2.25} />
        </div>
        <span className="hidden lg:inline font-display text-lg tracking-tight">Grace</span>
      </div>
      <nav className="flex-1 flex flex-col gap-1 px-2 lg:px-3 mt-2 overflow-y-auto scrollbar-thin">
        {navItems.map((item) => {
          const isActive = location.pathname === item.to
          return (
            <button
              key={item.to}
              title={item.label}
              onClick={() => navigate(item.to)}
              className={`w-full flex items-center justify-center lg:justify-start gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                isActive ? 'bg-highlighter text-ink' : 'text-paper/75 hover:bg-ink-light hover:text-paper'
              }`}
            >
              <item.icon className="w-4.5 h-4.5 shrink-0" strokeWidth={2} />
              <span className="hidden lg:inline">{item.label}</span>
            </button>
          )
        })}
      </nav>
      <div className="px-2 lg:px-4 pb-4 pt-3 border-t border-paper/10">
        <button
          onClick={() => navigate('/profile')}
          title="Profile"
          className={`w-full flex items-center justify-center lg:justify-start gap-2.5 px-2 py-2 rounded-lg transition-colors ${
            location.pathname === '/profile' ? 'bg-ink-light' : 'hover:bg-ink-light'
          }`}
        >
          <div className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-semibold text-ink shrink-0 bg-highlighter">
            {initial}
          </div>
          <div className="hidden lg:flex min-w-0 flex-col items-start">
            <p className="text-sm font-medium text-paper truncate max-w-40">{user?.name}</p>
            <p className="text-[10px] text-paper/50 truncate max-w-40">{user?.email}</p>
          </div>
        </button>
        <button
          onClick={() => {
            logout()
            navigate('/signin', { replace: true })
          }}
          title="Log out"
          className="flex items-center justify-center lg:justify-start gap-2.5 w-full px-2 py-2 mt-1 rounded-lg text-sm text-paper/60 hover:text-paper hover:bg-ink-light transition-colors"
        >
          <LogOut className="w-4 h-4" strokeWidth={2} />
          <span className="hidden lg:inline">Log out</span>
        </button>
      </div>
    </div>
  )
}

export default Sidebar
