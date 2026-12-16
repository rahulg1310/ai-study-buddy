import { useContext, useEffect, useRef, useState } from 'react'
import { LoaderCircle, Sparkles, Trash2, Upload } from 'lucide-react'
import api, { errorMessage } from '../api'
import PageLayout, { UploadButton } from '../components/PageLayout'
import ChatInput from '../components/ChatInput'
import ChatMessage from '../components/ChatMessage'
import Modal from '../components/Modal'
import EmptyState from '../ui/EmptyState'
import DocTabs from '../ui/DocTabs'
import { DocData } from '../context/DocumentsContext'
import { ChatData } from '../context/ChatContext'
import useActiveDocument from '../hooks/useActiveDocument'

const SUGGESTIONS = ['Summarize the key points', 'Explain the main idea in simple terms', 'Give me 3 quiz questions']

const Chat = () => {
  const { messages, setMessages, activeDocId, setActiveDocId, loadingHistory } = useContext(ChatData)
  const { docs } = useContext(DocData)
  const [sending, setSending] = useState(false)
  const [confirmClear, setConfirmClear] = useState(false)
  const bottomRef = useRef(null)

  useActiveDocument(docs, activeDocId, setActiveDocId)

  // Scroll to the newest message
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending])

  async function handleSend(text) {
    const docId = activeDocId
    setMessages((prev) => [...prev, { id: `tmp-${Date.now()}`, role: 'user', content: text }])
    setSending(true)
    try {
      const res = await api.post(`/documents/${docId}/chat`, { message: text })
      setMessages((prev) => [...prev.slice(0, -1), res.data.user_message, res.data.assistant_message])
    } catch (error) {
      setMessages((prev) => [...prev, { id: `err-${Date.now()}`, role: 'error', content: errorMessage(error) }])
    } finally {
      setSending(false)
    }
  }

  async function clearChat() {
    try {
      await api.delete(`/documents/${activeDocId}/chat`)
      setMessages([])
    } catch (error) {
      setMessages((prev) => [...prev, { id: `err-${Date.now()}`, role: 'error', content: errorMessage(error) }])
    } finally {
      setConfirmClear(false)
    }
  }

  const activeDoc = docs.find((doc) => doc.id === activeDocId)

  return (
    <PageLayout
      title="Chat"
      actions={
        <>
          {messages.length > 0 && (
            <button
              onClick={() => setConfirmClear(true)}
              className="inline-flex items-center gap-1.5 text-sm font-medium text-pencil-soft hover:text-ink px-3 py-2 rounded-lg hover:bg-paper-line/60"
            >
              <Trash2 className="w-4 h-4" />
              <span className="hidden sm:inline">Clear chat</span>
            </button>
          )}
          <UploadButton />
        </>
      }
    >
      <div className="flex flex-col px-4 sm:px-8 lg:px-16 py-6 h-[calc(100vh-4rem)]">
        <DocTabs docs={docs} activeId={activeDocId} onSelect={(doc) => setActiveDocId(doc.id)} />
        <div className="paper-card flex-1 flex flex-col overflow-hidden min-h-0">
          <div className="flex-1 overflow-y-auto p-4 space-y-4 scrollbar-thin">
            {docs.length === 0 ? (
              <EmptyState
                icon={Upload}
                title="No documents yet"
                description="Upload your first PDF, DOCX, or TXT file to start chatting."
              />
            ) : loadingHistory ? (
              <div className="flex justify-center py-16 text-pencil-soft">
                <LoaderCircle className="w-6 h-6 animate-spin" />
              </div>
            ) : messages.length === 0 ? (
              <EmptyState
                icon={Sparkles}
                title={`Ask anything about "${activeDoc?.title || ''}"`}
                description="Answers come only from this document, with the page they came from."
                action={
                  <div className="flex flex-wrap justify-center gap-2">
                    {SUGGESTIONS.map((s) => (
                      <button
                        key={s}
                        onClick={() => handleSend(s)}
                        className="text-xs font-medium px-3 py-1.5 rounded-full border border-paper-line bg-paper hover:border-pencil/40 text-pencil"
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                }
              />
            ) : (
              messages.map((m) => <ChatMessage key={m.id} message={m} />)
            )}
            {sending && (
              <div className="flex items-center gap-2 text-sm text-pencil-soft pl-9">
                <span className="flex gap-1">
                  <Dot /> <Dot delay="0.15s" /> <Dot delay="0.3s" />
                </span>
                thinking…
              </div>
            )}
            <div ref={bottomRef} />
          </div>
          {docs.length > 0 && <ChatInput onSend={handleSend} disabled={sending || loadingHistory} />}
        </div>
      </div>

      <Modal open={confirmClear} onClose={() => setConfirmClear(false)} title="Clear this chat?">
        <p className="text-sm text-pencil-soft mb-5">
          All messages about "{activeDoc?.title}" will be deleted. The document itself stays.
        </p>
        <div className="flex gap-3 justify-end">
          <button onClick={() => setConfirmClear(false)} className="px-4 py-2 rounded-lg border border-paper-line text-sm font-medium hover:bg-paper-line/50">
            Cancel
          </button>
          <button onClick={clearChat} className="px-4 py-2 rounded-lg bg-coral text-white text-sm font-semibold hover:bg-coral-dark">
            Clear chat
          </button>
        </div>
      </Modal>
    </PageLayout>
  )
}

const Dot = ({ delay = '0s' }) => (
  <span className="w-1.5 h-1.5 rounded-full bg-pencil-soft inline-block animate-bounce" style={{ animationDelay: delay }} />
)

export default Chat
