import { Upload } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import Sidebar from './Sidebar'

/*
  Shared page frame: sidebar on the left, sticky header on top.
  <PageLayout title="Analytics" actions={<button>...</button>}> ...page... </PageLayout>
  By default the header shows an "Upload" button; pass actions={null} to hide it.
*/
export const UploadButton = () => {
  const navigate = useNavigate()
  return (
    <button
      onClick={() => navigate('/documents')}
      className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink bg-highlighter hover:bg-highlighter-dark transition-colors px-3 py-2 rounded-lg"
    >
      <Upload className="w-4 h-4" strokeWidth={2.25} />
      <span className="hidden sm:inline">Upload</span>
    </button>
  )
}

const PageLayout = ({ title, actions = <UploadButton />, children }) => {
  return (
    <div className="min-h-screen flex bg-paper">
      <Sidebar />
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="flex items-center justify-between gap-3 px-4 sm:px-6 h-16 border-b border-paper-line bg-paper/95 backdrop-blur-sm sticky top-0 z-30">
          <h1 className="font-display text-xl text-ink truncate">{title}</h1>
          <div className="flex items-center gap-2 sm:gap-3">{actions}</div>
        </header>
        {children}
      </div>
    </div>
  )
}

export default PageLayout
