import { createContext, useEffect, useState } from 'react'
import api from '../api'

export const ChatData = createContext()

const ChatContext = ({ children }) => {
  const [messages, setMessages] = useState([])
  const [activeDocId, setActiveDocId] = useState(null)
  const [loadingHistory, setLoadingHistory] = useState(false)

  useEffect(() => {
    if (!activeDocId) return
    let cancelled = false
    async function fetchMessages() {
      setLoadingHistory(true)
      setMessages([])
      try {
        const res = await api.get(`/documents/${activeDocId}/chat`)
        if (!cancelled) setMessages(res.data)
      } catch (error) {
        console.log(error)
      } finally {
        if (!cancelled) setLoadingHistory(false)
      }
    }
    fetchMessages()
    // if the user switches document quickly, ignore the old response
    return () => {
      cancelled = true
    }
  }, [activeDocId])

  return (
    <ChatData.Provider value={{ messages, setMessages, activeDocId, setActiveDocId, loadingHistory }}>
      {children}
    </ChatData.Provider>
  )
}

export default ChatContext
