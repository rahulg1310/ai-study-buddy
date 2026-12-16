// The row of document "tabs" used on Chat, Flashcards and Quizzes
export default function DocTabs({ docs, activeId, onSelect }) {
  return (
    <div className="flex gap-2 overflow-x-auto pb-3 -mx-1 px-1 scrollbar-thin">
      {docs.map((doc) => (
        <button
          key={doc.id}
          onClick={() => onSelect(doc)}
          className={`shrink-0 text-sm font-medium px-3.5 py-2 rounded-lg whitespace-nowrap transition-colors max-w-64 truncate ${
            doc.id === activeId ? 'bg-ink text-paper' : 'paper-card text-pencil hover:border-pencil/30'
          }`}
        >
          {doc.title}
        </button>
      ))}
    </div>
  )
}
