import { useRef, useState } from 'react'
import { UploadCloud } from 'lucide-react'

const ACCEPTED = '.pdf,.docx,.txt,.md'
const MAX_FILE_SIZE = 25 * 1024 * 1024;

export default function UploadZone({ onFiles, busy, status }){
    const [dragging, setDragging] = useState(false);
    const inputRef = useRef(null);

    const handleFiles = ((fileList)=>{
        if (busy) return
        const files = Array.from(fileList || [])
        const validFiles = [];
        for (const file of files) {
            if (file.size > MAX_FILE_SIZE) {
                alert(`${file.name} exceeds the 25 MB limit.`);
                continue;
            }
            const ext = '.' + file.name.split('.').pop().toLowerCase()
            if (!ACCEPTED.split(',').includes(ext)) {
                alert(`${file.name} is not a PDF, DOCX or TXT file.`);
                continue;
            }
            validFiles.push(file);
        }
        if(validFiles.length) onFiles(validFiles)
    })

    return (
        <div
        onDragOver={(e)=>{
            e.preventDefault();
            setDragging(true);
        }}
        onDragLeave={()=> setDragging(false)}
        onDrop={(e)=>{
            e.preventDefault();
            setDragging(false);
            handleFiles(e.dataTransfer.files)
        }}
        onClick={()=>{ if (!busy) inputRef.current?.click() }}
        onKeyDown={(e)=>{ if ((e.key === 'Enter' || e.key === ' ') && !busy) inputRef.current?.click() }}
        role='button'
        tabIndex={0}
        className={`paper-card border-dashed ${busy ? 'cursor-wait opacity-80' : 'cursor-pointer'} text-center px-6 py-10 transition-colors ${
                    dragging
                        ? 'border-chalk-blue-dark bg-chalk-blue/10'
                        : 'hover:border-pencil/40'
                    }`}
        style={{ borderWidth: 2 }}
        >
            <input 
            ref={inputRef}
            type='file'
            accept={ACCEPTED}
            multiple
            className='hidden'
            onChange={(e)=>{
                handleFiles(e.target.files);
                e.target.value=''
            }}
             />
            <div className="w-12 h-12 rounded-full bg-highlighter/25 flex items-center justify-center mx-auto mb-3.5">
                <UploadCloud className="w-6 h-6 text-highlighter-dark" strokeWidth={1.75} />
            </div>
            <p className="text-sm font-semibold text-ink mb-1">
                {busy ? (status || 'Uploading…') : 'Drop your notes here, or click to browse'}
            </p>
            <p className="text-xs text-pencil-soft">
                {busy ? 'Reading and indexing your notes — bigger files take longer' : 'PDF, DOCX, or TXT — up to 25MB each'}
            </p>
        </div>
    )
}