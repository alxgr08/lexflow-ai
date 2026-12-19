import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { AlertTriangle, ArrowLeft, Download, FileText, Loader2, RefreshCw, Save, ScanLine, Trash2 } from 'lucide-react'
import ClassificationCard from '../components/ClassificationCard'
import EntitiesPanel from '../components/EntitiesPanel'
import { useToast } from '../components/Toast'
import { ConfirmDialog, EmptyState, PageHeader, Spinner, StatusBadge } from '../components/ui'
import { api, ApiError } from '../lib/api'
import { formatBytes, formatDateTime, isInProgress } from '../lib/format'
import type { Category, DocumentDetail } from '../lib/types'

type Tab = 'entities' | 'text' | 'pdf' | 'jobs'

function PdfViewer({ documentId }: { documentId: number }) {
  const [url, setUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let objectUrl: string | null = null
    api
      .documentFileUrl(documentId)
      .then((u) => {
        objectUrl = u
        setUrl(u)
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : 'No se pudo abrir el PDF'))
    return () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [documentId])

  if (error) return <p className="p-6 text-sm text-red-600">{error}</p>
  if (!url) return <Spinner label="Abriendo PDF…" />
  return <iframe src={url} title="Vista previa del PDF" className="h-[75vh] w-full rounded-b-xl" />
}

export default function DocumentDetailPage() {
  const { id } = useParams()
  const documentId = Number(id)
  const navigate = useNavigate()
  const { notify } = useToast()
  const [doc, setDoc] = useState<DocumentDetail | null>(null)
  const [categories, setCategories] = useState<Category[]>([])
  const [notFound, setNotFound] = useState(false)
  const [tab, setTab] = useState<Tab>('entities')
  const [form, setForm] = useState({ title: '', description: '' })
  const [saving, setSaving] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)

  const load = useCallback(async () => {
    try {
      const data = await api.getDocument(documentId)
      setDoc(data)
      return data
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) setNotFound(true)
      else notify('error', err instanceof ApiError ? err.message : 'No se pudo cargar el documento')
      return null
    }
  }, [documentId, notify])

  useEffect(() => {
    void load().then((data) => {
      if (data) {
        setForm({ title: data.title, description: data.description ?? '' })
      }
    })
    api.categories().then(setCategories).catch(() => setCategories([]))
  }, [load])

  const inProgress = doc ? isInProgress(doc.status) : false
  useEffect(() => {
    if (!inProgress) return
    const timer = setInterval(() => void load(), 2000)
    return () => clearInterval(timer)
  }, [inProgress, load])

  if (notFound) {
    return (
      <EmptyState
        icon={<FileText className="h-8 w-8" />}
        title="Documento no encontrado"
        text="No existe o no tienes permiso para verlo."
      />
    )
  }
  if (!doc) return <Spinner />

  const save = async (e: FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      await api.updateDocument(doc.id, {
        title: form.title,
        description: form.description.trim() || null,
      })
      await load()
      notify('success', 'Metadatos actualizados')
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'No se pudo guardar')
    } finally {
      setSaving(false)
    }
  }

  const reprocess = async () => {
    try {
      await api.reprocessDocument(doc.id)
      notify('info', 'Reprocesamiento iniciado')
      await load()
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'No se pudo reprocesar')
    }
  }

  const download = async () => {
    try {
      await api.downloadDocument(doc.id, doc.filename)
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'No se pudo descargar')
    }
  }

  const remove = async () => {
    setDeleting(true)
    try {
      await api.deleteDocument(doc.id)
      notify('success', 'Documento eliminado')
      navigate('/documentos', { replace: true })
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'No se pudo eliminar')
      setDeleting(false)
      setConfirmDelete(false)
    }
  }

  const tabClass = (t: Tab) =>
    `whitespace-nowrap px-4 py-2.5 text-sm font-semibold border-b-2 transition-colors ${
      tab === t ? 'border-blue-600 text-blue-700' : 'border-transparent text-slate-500 hover:text-slate-700'
    }`

  const pagesNeedingOcr = doc.pages.filter((p) => p.needs_ocr).length

  const goToPage = (page: number) => {
    setTab('text')
    requestAnimationFrame(() => document.getElementById(`page-${page}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
  }

  return (
    <div>
      <PageHeader
        icon={<FileText className="h-6 w-6" />}
        title={doc.title}
        subtitle={doc.filename}
        action={
          <div className="flex flex-wrap gap-2">
            <Link to="/documentos" className="btn-secondary">
              <ArrowLeft className="h-4 w-4" />
              Volver
            </Link>
            <button className="btn-secondary" onClick={download}>
              <Download className="h-4 w-4" />
              Descargar
            </button>
            <button className="btn-secondary" onClick={reprocess} disabled={inProgress}>
              <RefreshCw className={`h-4 w-4 ${inProgress ? 'animate-spin' : ''}`} />
              Reprocesar
            </button>
            <button
              className="inline-flex items-center gap-2 rounded-lg bg-red-50 px-4 py-2 text-sm font-semibold text-red-700 hover:bg-red-100"
              onClick={() => setConfirmDelete(true)}
            >
              <Trash2 className="h-4 w-4" />
              Eliminar
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-4 p-4 sm:p-6 xl:grid-cols-3">
        <div className="flex flex-col gap-4">
          <div className="card p-4">
            <h2 className="mb-3 font-semibold text-slate-800">Información</h2>
            <dl className="grid grid-cols-2 gap-x-3 gap-y-2 text-sm">
              <dt className="text-slate-500">Estado</dt>
              <dd>
                <StatusBadge status={doc.status} />
              </dd>
              <dt className="text-slate-500">Páginas</dt>
              <dd className="text-slate-800">{doc.page_count ?? '—'}</dd>
              <dt className="text-slate-500">Tamaño</dt>
              <dd className="text-slate-800">{formatBytes(doc.file_size)}</dd>
              <dt className="text-slate-500">Propietario</dt>
              <dd className="text-slate-800">{doc.owner.name}</dd>
              <dt className="text-slate-500">Cargado</dt>
              <dd className="text-slate-800">{formatDateTime(doc.created_at)}</dd>
              <dt className="text-slate-500">Procesado</dt>
              <dd className="text-slate-800">{formatDateTime(doc.processed_at)}</dd>
              <dt className="text-slate-500">SHA-256</dt>
              <dd className="truncate font-mono text-xs text-slate-600" title={doc.file_hash}>
                {doc.file_hash.slice(0, 16)}…
              </dd>
            </dl>
            {doc.is_scanned && (
              <p className="mt-3 flex gap-2 rounded-lg bg-amber-50 p-3 text-xs text-amber-800">
                <ScanLine className="h-4 w-4 shrink-0" />
                Documento escaneado: {pagesNeedingOcr} página(s) sin texto seleccionable. Requiere OCR (próxima fase).
              </p>
            )}
            {doc.status === 'error' && doc.error_message && (
              <p className="mt-3 flex gap-2 rounded-lg bg-red-50 p-3 text-xs text-red-800">
                <AlertTriangle className="h-4 w-4 shrink-0" />
                {doc.error_message}
              </p>
            )}
          </div>

          <ClassificationCard doc={doc} categories={categories} onChanged={load} />

          <form className="card flex flex-col gap-3 p-4" onSubmit={save}>
            <h2 className="font-semibold text-slate-800">Metadatos</h2>
            <div>
              <label className="label" htmlFor="title">
                Título
              </label>
              <input
                id="title"
                className="input"
                value={form.title}
                maxLength={255}
                required
                onChange={(e) => setForm({ ...form, title: e.target.value })}
              />
            </div>
            <div>
              <label className="label" htmlFor="description">
                Descripción
              </label>
              <textarea
                id="description"
                className="input min-h-24"
                maxLength={2000}
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
            </div>
            <button type="submit" className="btn-primary self-end" disabled={saving || !form.title.trim()}>
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
              Guardar
            </button>
          </form>
        </div>

        <div className="card xl:col-span-2">
          <div className="flex overflow-x-auto border-b border-slate-200 px-2" role="tablist">
            <button
              role="tab"
              aria-selected={tab === 'entities'}
              className={tabClass('entities')}
              onClick={() => setTab('entities')}
            >
              Datos extraídos
            </button>
            <button role="tab" aria-selected={tab === 'text'} className={tabClass('text')} onClick={() => setTab('text')}>
              Texto extraído
            </button>
            <button role="tab" aria-selected={tab === 'pdf'} className={tabClass('pdf')} onClick={() => setTab('pdf')}>
              Vista PDF
            </button>
            <button role="tab" aria-selected={tab === 'jobs'} className={tabClass('jobs')} onClick={() => setTab('jobs')}>
              Procesamiento
            </button>
          </div>

          {tab === 'entities' && (
            <EntitiesPanel
              documentId={doc.id}
              version={doc.processed_at ?? ''}
              ready={doc.status === 'completed'}
              onGoToPage={goToPage}
            />
          )}

          {tab === 'text' &&
            (inProgress ? (
              <Spinner label="Extrayendo texto…" />
            ) : doc.pages.length === 0 ? (
              <EmptyState icon={<FileText className="h-8 w-8" />} title="Sin texto" text="Este documento aún no tiene texto extraído." />
            ) : (
              <div className="max-h-[75vh] divide-y divide-slate-100 overflow-y-auto">
                {doc.pages.map((p) => (
                  <section key={p.page_number} id={`page-${p.page_number}`} className="scroll-mt-2 p-4">
                    <h3 className="mb-2 flex items-center gap-2 text-xs font-semibold tracking-wide text-slate-500 uppercase">
                      Página {p.page_number}
                      <span className="font-normal normal-case">· {p.char_count} caracteres</span>
                      {p.needs_ocr && <span className="rounded bg-amber-100 px-1.5 text-amber-800 normal-case">requiere OCR</span>}
                    </h3>
                    {p.text ? (
                      <p className="text-sm leading-relaxed whitespace-pre-wrap text-slate-700">{p.text}</p>
                    ) : (
                      <p className="text-sm text-slate-400 italic">Página sin texto seleccionable.</p>
                    )}
                  </section>
                ))}
              </div>
            ))}

          {tab === 'pdf' && <PdfViewer documentId={doc.id} />}

          {tab === 'jobs' && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold tracking-wide text-slate-500 uppercase">
                  <tr>
                    <th className="px-4 py-3">#</th>
                    <th className="px-4 py-3">Resultado</th>
                    <th className="px-4 py-3">Intentos</th>
                    <th className="px-4 py-3">Inicio</th>
                    <th className="px-4 py-3 text-right">Duración</th>
                    <th className="px-4 py-3">Error</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {doc.jobs.map((j) => (
                    <tr key={j.id}>
                      <td className="px-4 py-3 text-slate-500">{j.id}</td>
                      <td className="px-4 py-3">
                        {j.status === 'completed' ? '✅ Completado' : j.status === 'failed' ? '❌ Fallido' : '⏳ En curso'}
                      </td>
                      <td className="px-4 py-3">{j.attempts}</td>
                      <td className="px-4 py-3 whitespace-nowrap">{formatDateTime(j.started_at)}</td>
                      <td className="px-4 py-3 text-right">{j.duration_ms != null ? `${j.duration_ms} ms` : '—'}</td>
                      <td className="px-4 py-3 text-red-700">{j.error_message ?? ''}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {confirmDelete && (
        <ConfirmDialog
          title="Eliminar documento"
          message={`Se eliminará «${doc.title}», su archivo y todo el texto extraído. Esta acción no se puede deshacer.`}
          confirmLabel="Eliminar"
          busy={deleting}
          onConfirm={remove}
          onCancel={() => setConfirmDelete(false)}
        />
      )}
    </div>
  )
}
