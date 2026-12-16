import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import api from '../api'
import LoadModal from '../components/LoadModal'
import { UserData } from './UserContext'

export const DocData = createContext()

const DocumentsContext = ({ children }) => {
  const [docs, setDocs] = useState([])
  const [loadedFor, setLoadedFor] = useState(null) // which user's documents are loaded
  const { user } = useContext(UserData)

  const refreshDocs = useCallback(async () => {
    try {
      const res = await api.get('/documents')
      setDocs(res.data.documents)
    } catch (error) {
      console.log(error)
    }
  }, [])

  useEffect(() => {
    if (!user) return
    let cancelled = false
    api
      .get('/documents')
      .then((res) => !cancelled && setDocs(res.data.documents))
      .catch((error) => console.log(error))
      .finally(() => !cancelled && setLoadedFor(user.id))
    return () => {
      cancelled = true
    }
  }, [user])

  const loading = Boolean(user) && loadedFor !== user.id

  return (
    <>
      {/* after logout nobody should see the previous user's documents */}
      <DocData.Provider value={{ docs: user && !loading ? docs : [], setDocs, refreshDocs }}>
        {children}
      </DocData.Provider>
      {loading && <LoadModal />}
    </>
  )
}

export default DocumentsContext
