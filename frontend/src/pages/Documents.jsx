import { useContext, useState } from 'react'
import { FileStack, LoaderCircle, RefreshCw } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import api, { errorMessage } from '../api'
import PageLayout from '../components/PageLayout'
import UploadZone from '../components/UploadZone'
import DocumentCard from '../components/DocumentCard'
import Modal from '../components/Modal'
import LoadModal from '../components/LoadModal'
import EmptyState from '../ui/EmptyState'
import ErrorBanner from '../ui/ErrorBanner'
import { DocData } from '../context/DocumentsContext'

const Documents = () => {
  const { docs, setDocs } = useContext(DocData)
  const [docPendingDelete, setDocPendingDelete] = useState(null)
  const [uploadStatus, setUploadStatus] = useState('')
  const [deleting, setDeleting] = useState(false)
  const [errors, setErrors] = useState([])

  // summary modal
  const [summaryDoc, setSummaryDoc] = useState(null)
  const [summary, setSummary] = useState('')
  const [summaryLoading, setSummaryLoading] = useState(false)
  const [summaryError, setSummaryError] = useState('')

  async function handleFiles(files) {
    setErrors([])
    const failed = []
    for (const [index, file] of files.entries()) {
      setUploadStatus(`Uploading ${index + 1} of ${files.length}: ${file.name}`)
      const formData = new FormData()
      formData.append('file', file)
      try {
        const res = await api.post('/documents', formData)
        setDocs((prev) => [res.data, ...prev])
      } catch (error) {
        failed.push(`${file.name}: ${errorMessage(error)}`)
      }
    }
    setErrors(failed)
    setUploadStatus('')
  }

  async function confirmDelete() {
    setDeleting(true)
    try {
      await api.delete(`/documents/${docPendingDelete.id}`)
      setDocs((prev) => prev.filter((doc) => doc.id !== docPendingDelete.id))
      setDocPendingDelete(null)
    } catch (error) {
      setErrors([errorMessage(error)])
      setDocPendingDelete(null)
    } finally {
      setDeleting(false)
    }
  }

  async function loadSummary(doc, regenerate = false) {
    setSummaryDoc(doc)
    setSummary('')
    setSummaryError('')
    setSummaryLoading(true)
    try {
      const res = regenerate
        ? await api.post(`/documents/${doc.id}/summary`)
        : await api.get(`/documents/${doc.id}/summary`)
      setSummary(res.data.summary)
      setDocs((prev) => prev.map((d) => (d.id === doc.id ? { ...d, has_summary: true } : d)))
    } catch (error) {
      setSummaryError(errorMessage(error))
    } finally {
      setSummaryLoading(false)
    }
  }

  return (
    <PageLayout title="Documents" actions={null}>
      <div className="w-full max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
        <UploadZone onFiles={handleFiles} busy={Boolean(uploadStatus)} status={uploadStatus} />
        {errors.map((message, i) => (
          <ErrorBanner key={i} message={message} onClose={() => setErrors((prev) => prev.filter((_, j) => j !== i))} />
        ))}
        {docs.length === 0 ? (
          <EmptyState
            icon={FileStack}
            title="Nothing uploaded yet"
            description="Drop a PDF, Word doc, or text file above to get started. Then get a summary, flashcards and quizzes in one click."
          />
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {docs.map((doc) => (
              <DocumentCard key={doc.id} doc={doc} onDelete={setDocPendingDelete} onSummary={(d) => loadSummary(d)} />
            ))}
          </div>
        )}
      </div>

      <Modal open={Boolean(docPendingDelete)} onClose={() => setDocPendingDelete(null)} title="Delete this document?">
        <p className="text-sm text-pencil-soft mb-5">
          "{docPendingDelete?.title}" and its flashcards, quizzes, scores and chat history will be removed. This can't be
          undone.
        </p>
        <div className="flex gap-3 justify-end">
          <button onClick={() => setDocPendingDelete(null)} className="px-4 py-2 rounded-lg border border-paper-line text-sm font-medium hover:bg-paper-line/50">
            Cancel
          </button>
          <button disabled={deleting} onClick={confirmDelete} className="px-4 py-2 rounded-lg bg-coral text-white text-sm font-semibold hover:bg-coral-dark disabled:opacity-60">
            {deleting ? 'Deleting…' : 'Delete'}
          </button>
        </div>
      </Modal>

      <Modal open={Boolean(summaryDoc)} onClose={() => setSummaryDoc(null)} title={summaryDoc?.title || 'Summary'} wide>
        {summaryLoading ? (
          <div className="flex flex-col items-center gap-3 py-12 text-pencil-soft text-sm">
            <LoaderCircle className="w-6 h-6 animate-spin" />
            Reading your document… this can take a few seconds.
          </div>
        ) : summaryError ? (
          <ErrorBanner message={summaryError} />
        ) : (
          <>
            <div className="markdown text-sm leading-relaxed text-pencil">
              <ReactMarkdown>{summary}</ReactMarkdown>
            </div>
            <div className="flex justify-end mt-5">
              <button
                onClick={() => loadSummary(summaryDoc, true)}
                className="inline-flex items-center gap-1.5 text-sm font-medium text-pencil-soft hover:text-ink"
              >
                <RefreshCw className="w-4 h-4" /> Regenerate
              </button>
            </div>
          </>
        )}
      </Modal>
      {deleting && <LoadModal />}
    </PageLayout>
  )
}

export default Documents
