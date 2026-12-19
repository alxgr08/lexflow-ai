import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { AlertCircle, FileSearch, FileSpreadsheet, FileText, Loader2, ScanLine, Upload } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { ConfidenceBadge } from '../components/ClassificationCard'
import { useToast } from '../components/Toast'
import UploadPanel from '../components/UploadPanel'
import { EmptyState, PageHeader, Pagination, Spinner, StatusBadge } from '../components/ui'
import { api, ApiError } from '../lib/api'
import { formatBytes, formatDateTime, isInProgress, STATUS_LABELS } from '../lib/format'
import type { Category, DocumentFilters, DocumentItem, DocumentStatus, Paginated } from '../lib/types'

const PAGE_SIZE = 15
const FILTER_KEYS = ['q', 'category_id', 'status', 'needs_review', 'date_from', 'date_to', 'sort', 'order'] as const

export default function DocumentsPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const [params, setParams] = useSearchParams()
  const [data, setData] = useState<Paginated<DocumentItem> | null>(null)
  const [categories, setCategories] = useState<Category[]>([])
  const [showUpload, setShowUpload] = useState(false)
  const [search, setSearch] = useState(params.get('q') ?? '')
  const [exporting, setExporting] = useState(false)

  const page = Number(params.get('page') ?? '1')
  const filters: DocumentFilters = {
    ...Object.fromEntries(FILTER_KEYS.map((k) => [k, params.get(k) ?? undefined])),
    page,
    page_size: PAGE_SIZE,
  }
  const filtersKey = params.toString()

  const updateParams = (changes: Record<string, string>) => {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value)
      else next.delete(key)
    }
    if (!('page' in changes)) next.delete('page')
    setParams(next, { replace: true })
  }

  const load = useCallback(
    async (silent = false) => {
      try {
        setData(await api.listDocuments(filters))
      } catch (err) {
        if (!silent) {
          notify('error', err instanceof ApiError ? err.message : 'No se pudo cargar los documentos')
          setData((prev) => prev ?? { items: [], total: 0, page: 1, page_size: PAGE_SIZE })
        }
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [filtersKey, notify],
  )

  useEffect(() => {
    void load()
  }, [load])

  useEffect(() => {
    api.categories().then(setCategories).catch(() => setCategories([]))
  }, [])

  // Debounced text search
  useEffect(() => {
    const id = setTimeout(() => {
      if (search !== (params.get('q') ?? '')) updateParams({ q: search.trim() })
    }, 350)
    return () => clearTimeout(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search])

  // Poll while any visible document is still being processed
  const hasInProgress = data?.items.some((d) => isInProgress(d.status)) ?? false
  useEffect(() => {
    if (!hasInProgress) return
    const id = setInterval(() => void load(true), 2000)
    return () => clearInterval(id)
  }, [hasInProgress, load])

  const exportExcel = async () => {
    setExporting(true)
    try {
      const reportFilters = Object.fromEntries(
        FILTER_KEYS.filter((k) => k !== 'sort' && k !== 'order').map((k) => [k, params.get(k) ?? undefined]),
      )
      await api.downloadReport('excel', reportFilters)
      notify('success', 'Reporte Excel generado con los filtros actuales')
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'No se pudo generar el reporte')
    } finally {
      setExporting(false)
    }
  }

  const hasFilters = FILTER_KEYS.some((k) => k !== 'sort' && k !== 'order' && params.get(k))

  return (
    <div>
      <PageHeader
        icon={<FileText className="h-6 w-6" />}
        title="Documentos"
        subtitle={user?.role === 'admin' ? 'Todos los documentos del sistema' : 'Tus documentos cargados'}
        action={
          <div className="flex flex-wrap gap-2">
            <button
              className="btn-secondary"
              onClick={exportExcel}
              disabled={exporting || !data?.total}
              title="Exportar a Excel los documentos que coinciden con los filtros"
            >
              {exporting ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSpreadsheet className="h-4 w-4" />}
              Exportar
            </button>
            <button className="btn-primary" onClick={() => setShowUpload((v) => !v)}>
              <Upload className="h-4 w-4" />
              Cargar PDF
            </button>
          </div>
        }
      />

      <div className="flex flex-col gap-4 p-4 sm:p-6">
        {showUpload && <UploadPanel onUploaded={() => void load(true)} onClose={() => setShowUpload(false)} />}

        <div className="card grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-6">
          <div className="sm:col-span-2">
            <label className="label" htmlFor="q">
              Buscar
            </label>
            <input
              id="q"
              className="input"
              placeholder="Título, contenido, monto, expediente…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="category">
              Categoría
            </label>
            <select
              id="category"
              className="input"
              value={params.get('category_id') ?? ''}
              onChange={(e) => updateParams({ category_id: e.target.value })}
            >
              <option value="">Todas</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="status">
              Estado
            </label>
            <select
              id="status"
              className="input"
              value={params.get('status') ?? ''}
              onChange={(e) => updateParams({ status: e.target.value })}
            >
              <option value="">Todos</option>
              {(Object.keys(STATUS_LABELS) as DocumentStatus[]).map((s) => (
                <option key={s} value={s}>
                  {STATUS_LABELS[s]}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="date_from">
              Desde
            </label>
            <input
              id="date_from"
              type="date"
              className="input"
              value={params.get('date_from') ?? ''}
              onChange={(e) => updateParams({ date_from: e.target.value })}
            />
          </div>
          <div>
            <label className="label" htmlFor="date_to">
              Hasta
            </label>
            <input
              id="date_to"
              type="date"
              className="input"
              value={params.get('date_to') ?? ''}
              onChange={(e) => updateParams({ date_to: e.target.value })}
            />
          </div>
          <div className="flex flex-wrap items-end gap-3 sm:col-span-2 lg:col-span-6">
            <div>
              <label className="label" htmlFor="needs_review">
                Revisión
              </label>
              <select
                id="needs_review"
                className="input"
                value={params.get('needs_review') ?? ''}
                onChange={(e) => updateParams({ needs_review: e.target.value })}
              >
                <option value="">Todos</option>
                <option value="true">Pendientes de revisión</option>
                <option value="false">Sin pendientes</option>
              </select>
            </div>
            <div>
              <label className="label" htmlFor="sort">
                Ordenar por
              </label>
              <select
                id="sort"
                className="input"
                value={`${params.get('sort') ?? 'created_at'}:${params.get('order') ?? 'desc'}`}
                onChange={(e) => {
                  const [sort, order] = e.target.value.split(':')
                  updateParams({ sort, order })
                }}
              >
                <option value="created_at:desc">Más recientes</option>
                <option value="created_at:asc">Más antiguos</option>
                <option value="title:asc">Título (A-Z)</option>
                <option value="title:desc">Título (Z-A)</option>
                <option value="file_size:desc">Tamaño (mayor)</option>
                <option value="page_count:desc">Páginas (más)</option>
              </select>
            </div>
            {hasFilters && (
              <button
                className="btn-secondary"
                onClick={() => {
                  setSearch('')
                  setParams(new URLSearchParams(), { replace: true })
                }}
              >
                Limpiar filtros
              </button>
            )}
          </div>
        </div>

        <div className="card overflow-hidden">
          {!data ? (
            <Spinner />
          ) : data.items.length === 0 ? (
            hasFilters ? (
              <EmptyState
                icon={<FileSearch className="h-8 w-8" />}
                title="Sin resultados"
                text="Ningún documento coincide con los filtros aplicados."
              />
            ) : (
              <EmptyState
                icon={<FileText className="h-8 w-8" />}
                title="Aún no hay documentos"
                text="Carga tu primer PDF con el botón «Cargar PDF». El texto se extraerá automáticamente."
              />
            )
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-50 text-xs font-semibold tracking-wide text-slate-500 uppercase">
                    <tr>
                      <th className="px-4 py-3">Documento</th>
                      <th className="px-4 py-3">Categoría</th>
                      <th className="px-4 py-3">Estado</th>
                      <th className="px-4 py-3 text-right">Páginas</th>
                      <th className="px-4 py-3 text-right">Tamaño</th>
                      <th className="px-4 py-3">Cargado</th>
                      {user?.role === 'admin' && <th className="px-4 py-3">Propietario</th>}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.items.map((d) => (
                      <tr key={d.id} className="hover:bg-slate-50">
                        <td className="max-w-xs px-4 py-3">
                          <Link to={`/documentos/${d.id}`} className="font-semibold text-blue-700 hover:underline">
                            {d.title}
                          </Link>
                          <div className="flex items-center gap-1 truncate text-xs text-slate-500">
                            {d.is_scanned && <ScanLine className="h-3.5 w-3.5 text-amber-600" aria-label="Escaneado" />}
                            {d.filename}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          <div className="flex flex-wrap items-center gap-1.5">
                            {d.category?.name ?? <span className="text-slate-400">Sin categoría</span>}
                            {d.classification && !d.classification.manually_corrected && (
                              <ConfidenceBadge confidence={d.classification.confidence} needsReview={d.needs_review} />
                            )}
                            {d.needs_review && d.status === 'completed' && (
                              <AlertCircle className="h-4 w-4 text-amber-600" aria-label="Pendiente de revisión" />
                            )}
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={d.status} />
                        </td>
                        <td className="px-4 py-3 text-right text-slate-600">{d.page_count ?? '—'}</td>
                        <td className="px-4 py-3 text-right text-slate-600">{formatBytes(d.file_size)}</td>
                        <td className="px-4 py-3 whitespace-nowrap text-slate-600">{formatDateTime(d.created_at)}</td>
                        {user?.role === 'admin' && <td className="px-4 py-3 text-slate-600">{d.owner.name}</td>}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination
                page={page}
                pageSize={PAGE_SIZE}
                total={data.total}
                onChange={(p) => updateParams({ page: String(p) })}
              />
            </>
          )}
        </div>
      </div>
    </div>
  )
}
