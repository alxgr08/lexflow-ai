import { useRef, useState, type DragEvent } from 'react'
import { CheckCircle2, Copy, FileUp, Loader2, X, XCircle } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import type { UploadItemResult } from '../lib/types'
import { useToast } from './Toast'

const resultIcon = {
  created: <CheckCircle2 className="h-4 w-4 shrink-0 text-green-600" />,
  duplicate: <Copy className="h-4 w-4 shrink-0 text-amber-600" />,
  rejected: <XCircle className="h-4 w-4 shrink-0 text-red-600" />,
}

export default function UploadPanel({ onUploaded, onClose }: { onUploaded: () => void; onClose: () => void }) {
  const { notify } = useToast()
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const [busy, setBusy] = useState(false)
  const [results, setResults] = useState<UploadItemResult[]>([])

  const upload = async (fileList: FileList | null) => {
    const files = Array.from(fileList ?? [])
    if (files.length === 0) return
    setBusy(true)
    try {
      const res = await api.uploadDocuments(files)
      setResults(res.results)
      if (res.created > 0) {
        notify('success', `${res.created} documento(s) cargado(s). El procesamiento comenzó.`)
        onUploaded()
      }
      if (res.created === 0) notify('info', 'No se cargó ningún documento nuevo')
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'No se pudo cargar los archivos')
    } finally {
      setBusy(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDragging(false)
    if (!busy) void upload(e.dataTransfer.files)
  }

  return (
    <div className="card p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-semibold text-slate-800">Cargar documentos</h2>
        <button onClick={onClose} className="text-slate-400 hover:text-slate-600" aria-label="Cerrar carga">
          <X className="h-5 w-5" />
        </button>
      </div>
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={`flex flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-4 py-8 text-center transition-colors ${
          dragging ? 'border-blue-500 bg-blue-50' : 'border-slate-300 bg-slate-50'
        }`}
      >
        {busy ? <Loader2 className="h-8 w-8 animate-spin text-blue-600" /> : <FileUp className="h-8 w-8 text-slate-400" />}
        <p className="text-sm text-slate-600">
          Arrastra tus PDF aquí o{' '}
          <button
            type="button"
            className="font-semibold text-blue-600 hover:underline disabled:opacity-50"
            onClick={() => inputRef.current?.click()}
            disabled={busy}
          >
            selecciónalos
          </button>
        </p>
        <p className="text-xs text-slate-400">Solo PDF · hasta 10 archivos por carga · 20 MB máximo cada uno</p>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          className="hidden"
          onChange={(e) => void upload(e.target.files)}
        />
      </div>
      {results.length > 0 && (
        <ul className="mt-3 divide-y divide-slate-100 text-sm">
          {results.map((r, i) => (
            <li key={`${r.filename}-${i}`} className="flex items-start gap-2 py-2">
              {resultIcon[r.status]}
              <span className="font-medium text-slate-700">{r.filename}</span>
              <span className="text-slate-500">— {r.message}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
