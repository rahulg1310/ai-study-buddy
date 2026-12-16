import { createContext, useState } from 'react'
import { clearSession, getStoredUser, getToken, saveSession } from '../api'

export const UserData = createContext()

const UserContext = ({ children }) => {
  // only treat someone as logged in if we have BOTH a user and a token
  const [user, setUserState] = useState(() => (getToken() ? getStoredUser() : null))

  function login(token, userInfo) {
    saveSession(token, userInfo)
    setUserState(userInfo)
  }

  function logout() {
    clearSession()
    setUserState(null)
  }

  // update the saved user (e.g. after changing the name in Profile)
  function setUser(userInfo) {
    if (userInfo) localStorage.setItem('user', JSON.stringify(userInfo))
    setUserState(userInfo)
  }

  return (
    <UserData.Provider value={{ user, setUser, login, logout }}>
      {children}
    </UserData.Provider>
  )
}

export default UserContext
