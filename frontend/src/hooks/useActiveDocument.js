import { useEffect, useRef } from 'react'
import { useLocation } from 'react-router-dom'

/*
  Keeps a valid "active document" selected on pages with document tabs.

  - If another page sent us here with navigate('/chat', { state: { docId: 5 } }),
    document 5 is selected (only once, so clicking other tabs still works).
  - Otherwise, if nothing valid is selected, the first document is selected.
*/
export default function useActiveDocument(docs, activeId, setActiveId) {
  const location = useLocation()
  const handledKey = useRef(null)

  useEffect(() => {
    if (docs.length === 0) return
    const requested = location.state?.docId
    if (requested && handledKey.current !== location.key && docs.some((d) => d.id === requested)) {
      handledKey.current = location.key
      setActiveId(requested)
      return
    }
    if (!activeId || !docs.some((d) => d.id === activeId)) {
      setActiveId(docs[0].id)
    }
  }, [docs, location, activeId, setActiveId])
}
