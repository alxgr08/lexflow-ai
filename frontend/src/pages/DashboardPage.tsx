import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { FileSpreadsheet, FileText, LayoutDashboard, Loader2, RotateCcw } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { useToast } from '../components/Toast'
import { EmptyState, PageHeader, Spinner } from '../components/ui'
import { api, ApiError } from '../lib/api'
import { STATUS_LABELS } from '../lib/format'
import type {
  Category,
  CategoryCount,
  ConfidenceBin,
  DashboardFilters,
  DashboardStats,
  TimelinePoint,
  UserSummary,
} from '../lib/types'

type Granularity = 'day' | 'week' | 'month'

// Chart roles (validated default palette: categorical slots 1 and 2, recessive ink for axes and grid).
const SERIES_1 = '#257de0'
const SERIES_2 = '#f47230'
const AXIS_INK = '#64748b'
const GRID_INK = '#e2e8f0'
const REFERENCE_INK = '#475569'

const pct = (v: number | null) => (v == null ? '—' : `${Math.round(v * 100)} %`)
const number = (v: number) => v.toLocaleString('es-PE')

function formatPeriod(period: string, granularity: Granularity): string {
  const d = new Date(`${period}T00:00:00`)
  if (granularity === 'month') return d.toLocaleDateString('es-PE', { month: 'short', year: '2-digit' })
  return d.toLocaleDateString('es-PE', { day: '2-digit', month: 'short' })
}

function StatTile({ label, value, hint, to }: { label: string; value: string; hint?: string; to?: string }) {
  const body = (
    <>
      <p className="text-xs font-semibold tracking-wide text-slate-500 uppercase">{label}</p>
      <p className="mt-1 text-3xl font-bold text-slate-800 tabular-nums">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </>
  )
  return to ? (
    <Link to={to} className="card block p-4 transition-shadow hover:shadow-md">
      {body}
    </Link>
  ) : (
    <div className="card p-4">{body}</div>
  )
}

function ChartCard({
  title,
  subtitle,
  action,
  table,
  children,
}: {
  title: string
  subtitle: string
  action?: ReactNode
  table: ReactNode
  children: ReactNode
}) {
  return (
    <section className="card flex flex-col p-4">
      <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-semibold text-slate-800">{title}</h2>
          <p className="text-xs text-slate-500">{subtitle}</p>
        </div>
        {action}
      </div>
      {children}
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-xs font-semibold text-blue-700">Ver datos en tabla</summary>
        <div className="mt-2 max-h-60 overflow-auto">{table}</div>
      </details>
    </section>
  )
}

function DataTable({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <table className="w-full text-left text-xs">
      <thead className="bg-slate-50 text-slate-500">
        <tr>
          {head.map((h, i) => (
            <th key={h} className={`px-2 py-1.5 font-semibold ${i > 0 ? 'text-right' : ''}`}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {rows.map((r) => (
          <tr key={String(r[0])}>
            {r.map((cell, i) => (
              <td key={i} className={`px-2 py-1 ${i > 0 ? 'text-right tabular-nums' : ''}`}>
                {cell}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

const tooltipStyle = {
  contentStyle: { borderRadius: 8, borderColor: GRID_INK, fontSize: 12 },
  labelStyle: { color: '#1e293b', fontWeight: 600 },
}

export default function DashboardPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const isAdmin = user?.role === 'admin'
  const [filters, setFilters] = useState<DashboardFilters>({})
  const [granularity, setGranularity] = useState<Granularity>('day')
  const [categories, setCategories] = useState<Category[]>([])
  const [users, setUsers] = useState<UserSummary[]>([])
  const [stats, setStats] = useState<DashboardStats | null>(null)
  const [byCategory, setByCategory] = useState<CategoryCount[]>([])
  const [timeline, setTimeline] = useState<TimelinePoint[]>([])
  const [confidence, setConfidence] = useState<ConfidenceBin[]>([])
  const [error, setError] = useState<string | null>(null)
  const [exporting, setExporting] = useState<'excel' | 'csv' | null>(null)

  useEffect(() => {
    api.categories().then(setCategories).catch(() => setCategories([]))
    if (isAdmin) api.users().then(setUsers).catch(() => setUsers([]))
  }, [isAdmin])

  useEffect(() => {
    let cancelled = false
    Promise.all([
      api.dashboardStats(filters),
      api.dashboardCategories(filters),
      api.dashboardConfidence(filters),
    ])
      .then(([s, c, conf]) => {
        if (cancelled) return
        setStats(s)
        setByCategory(c)
        setConfidence(conf)
        setError(null)
      })
      .catch((err) => !cancelled && setError(err instanceof ApiError ? err.message : 'No se pudo cargar el dashboard'))
    return () => {
      cancelled = true
    }
  }, [filters])

  useEffect(() => {
    let cancelled = false
    api
      .dashboardTimeline(filters, granularity)
      .then((t) => !cancelled && setTimeline(t))
      .catch(() => !cancelled && setTimeline([]))
    return () => {
      cancelled = true
    }
  }, [filters, granularity])

  const categoryData = useMemo(() => byCategory.filter((c) => c.count > 0).sort((a, b) => b.count - a.count), [byCategory])
  const confidenceData = useMemo(
    () => confidence.map((b) => ({ ...b, label: `${Math.round(b.from * 100)}–${Math.round(b.to * 100)}` })),
    [confidence],
  )

  const setFilter = (key: keyof DashboardFilters, value: string) =>
    setFilters((f) => ({ ...f, [key]: value || undefined }))
  const hasFilters = Object.values(filters).some(Boolean)

  const exportReport = async (format: 'excel' | 'csv') => {
    setExporting(format)
    try {
      await api.downloadReport(format, { ...filters })
      notify('success', format === 'excel' ? 'Reporte Excel generado' : 'CSV generado')
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'No se pudo generar el reporte')
    } finally {
      setExporting(null)
    }
  }

  const exportButtons = (
    <div className="flex flex-wrap gap-2">
      <button className="btn-primary" onClick={() => exportReport('excel')} disabled={exporting !== null}>
        {exporting === 'excel' ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSpreadsheet className="h-4 w-4" />}
        Exportar Excel
      </button>
      <button className="btn-secondary" onClick={() => exportReport('csv')} disabled={exporting !== null}>
        {exporting === 'csv' ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4" />}
        CSV
      </button>
    </div>
  )

  const threshold = stats?.review_threshold ?? 0.6
  const thresholdLabel = confidenceData.find((b) => b.from <= threshold && threshold < b.to)?.label

  return (
    <div>
      <PageHeader
        icon={<LayoutDashboard className="h-6 w-6" />}
        title="Dashboard"
        subtitle="Indicadores calculados en tiempo real sobre tus documentos"
        action={exportButtons}
      />

      <div className="flex flex-col gap-4 p-4 sm:p-6">
        <div className="card flex flex-wrap items-end gap-3 p-3" role="group" aria-label="Filtros del dashboard">
          <div>
            <label className="label" htmlFor="f-from">
              Desde
            </label>
            <input
              id="f-from"
              type="date"
              className="input"
              value={filters.date_from ?? ''}
              max={filters.date_to}
              onChange={(e) => setFilter('date_from', e.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="f-to">
              Hasta
            </label>
            <input
              id="f-to"
              type="date"
              className="input"
              value={filters.date_to ?? ''}
              min={filters.date_from}
              onChange={(e) => setFilter('date_to', e.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="f-category">
              Categoría
            </label>
            <select id="f-category" className="input" value={filters.category_id ?? ''} onChange={(e) => setFilter('category_id', e.target.value)}>
              <option value="">Todas</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="f-status">
              Estado
            </label>
            <select id="f-status" className="input" value={filters.status ?? ''} onChange={(e) => setFilter('status', e.target.value)}>
              <option value="">Todos</option>
              {Object.entries(STATUS_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          {isAdmin && (
            <div>
              <label className="label" htmlFor="f-owner">
                Usuario
              </label>
              <select id="f-owner" className="input" value={filters.owner_id ?? ''} onChange={(e) => setFilter('owner_id', e.target.value)}>
                <option value="">Todos</option>
                {users.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name}
                  </option>
                ))}
              </select>
            </div>
          )}
          {hasFilters && (
            <button className="btn-secondary" onClick={() => setFilters({})}>
              <RotateCcw className="h-4 w-4" />
              Limpiar
            </button>
          )}
        </div>

        {error ? (
          <p className="card p-6 text-sm text-red-600">{error}</p>
        ) : !stats ? (
          <Spinner />
        ) : stats.total_documents === 0 ? (
          <div className="card">
            <EmptyState
              icon={<LayoutDashboard className="h-8 w-8" />}
              title={hasFilters ? 'Sin documentos para estos filtros' : 'Aún no hay documentos'}
              text={hasFilters ? 'Cambia o limpia los filtros.' : 'Carga PDFs en la sección Documentos para ver indicadores.'}
            />
          </div>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
              <StatTile label="Documentos" value={number(stats.total_documents)} hint={`${number(stats.total_pages)} páginas`} />
              <StatTile
                label="Procesados"
                value={number(stats.completed)}
                hint={`${stats.pending} en cola · ${stats.errors} con error`}
              />
              <StatTile
                label="Clasif. automática"
                value={pct(stats.auto_classification_rate)}
                hint={`confianza ≥ ${pct(stats.review_threshold)}`}
              />
              <StatTile
                label="Por revisar"
                value={number(stats.needs_review)}
                hint={`${stats.manually_reviewed} revisados a mano`}
                to="/documentos?needs_review=true"
              />
              <StatTile
                label="Tiempo promedio"
                value={stats.avg_processing_ms == null ? '—' : `${(stats.avg_processing_ms / 1000).toFixed(1)} s`}
                hint={`${stats.processing_jobs} procesamientos`}
              />
              <StatTile label="Datos extraídos" value={number(stats.extracted_entities)} hint="fechas, montos, partes…" />
            </div>

            <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
              <ChartCard
                title="Documentos por categoría"
                subtitle="Categoría vigente (automática o corregida)"
                table={<DataTable head={['Categoría', 'Documentos']} rows={byCategory.map((c) => [c.name, c.count])} />}
              >
                <ResponsiveContainer width="100%" height={Math.max(160, categoryData.length * 36)}>
                  <BarChart data={categoryData} layout="vertical" margin={{ left: 8, right: 36 }} barCategoryGap={6}>
                    <XAxis type="number" hide allowDecimals={false} />
                    <YAxis
                      type="category"
                      dataKey="name"
                      width={150}
                      tickLine={false}
                      axisLine={false}
                      tick={{ fill: AXIS_INK, fontSize: 12 }}
                    />
                    <Tooltip {...tooltipStyle} cursor={{ fill: '#f1f5f9' }} formatter={(v) => [v, 'Documentos']} />
                    <Bar dataKey="count" fill={SERIES_1} radius={[0, 4, 4, 0]} maxBarSize={22}>
                      <LabelList dataKey="count" position="right" fill="#334155" fontSize={12} />
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </ChartCard>

              <ChartCard
                title="Actividad en el tiempo"
                subtitle="Documentos cargados y procesados por periodo (UTC)"
                action={
                  <div className="flex rounded-lg bg-slate-100 p-0.5 text-xs font-semibold" role="group" aria-label="Agrupar por">
                    {(['day', 'week', 'month'] as const).map((g) => (
                      <button
                        key={g}
                        className={`rounded-md px-2.5 py-1 ${granularity === g ? 'bg-white text-slate-800 shadow-sm' : 'text-slate-500'}`}
                        aria-pressed={granularity === g}
                        onClick={() => setGranularity(g)}
                      >
                        {{ day: 'Día', week: 'Semana', month: 'Mes' }[g]}
                      </button>
                    ))}
                  </div>
                }
                table={
                  <DataTable
                    head={['Periodo', 'Cargados', 'Procesados']}
                    rows={timeline.map((t) => [formatPeriod(t.period, granularity), t.uploaded, t.processed])}
                  />
                }
              >
                <ResponsiveContainer width="100%" height={260}>
                  <LineChart data={timeline} margin={{ top: 8, right: 16, left: -16 }}>
                    <CartesianGrid stroke={GRID_INK} vertical={false} />
                    <XAxis
                      dataKey="period"
                      tickFormatter={(p: string) => formatPeriod(p, granularity)}
                      tick={{ fill: AXIS_INK, fontSize: 12 }}
                      tickLine={false}
                      axisLine={{ stroke: GRID_INK }}
                      minTickGap={16}
                    />
                    <YAxis allowDecimals={false} tick={{ fill: AXIS_INK, fontSize: 12 }} tickLine={false} axisLine={false} />
                    <Tooltip
                      {...tooltipStyle}
                      labelFormatter={(p) => formatPeriod(String(p), granularity)}
                      cursor={{ stroke: AXIS_INK, strokeDasharray: '3 3' }}
                    />
                    <Legend iconType="plainline" wrapperStyle={{ fontSize: 12, color: AXIS_INK }} />
                    <Line
                      type="monotone"
                      dataKey="uploaded"
                      name="Cargados"
                      stroke={SERIES_1}
                      strokeWidth={2}
                      dot={timeline.length <= 1 ? { r: 4 } : false}
                      activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="processed"
                      name="Procesados"
                      stroke={SERIES_2}
                      strokeWidth={2}
                      dot={timeline.length <= 1 ? { r: 4 } : false}
                      activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </ChartCard>

              <ChartCard
                title="Confianza del clasificador"
                subtitle={`Última predicción automática por documento. Por debajo de ${pct(threshold)} se pide revisión humana.`}
                table={
                  <DataTable
                    head={['Confianza (%)', 'Documentos']}
                    rows={confidenceData.map((b) => [b.label, b.count])}
                  />
                }
              >
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={confidenceData} margin={{ top: 20, right: 16, left: -16 }} barCategoryGap={2}>
                    <CartesianGrid stroke={GRID_INK} vertical={false} />
                    <XAxis dataKey="label" tick={{ fill: AXIS_INK, fontSize: 11 }} tickLine={false} axisLine={{ stroke: GRID_INK }} />
                    <YAxis allowDecimals={false} tick={{ fill: AXIS_INK, fontSize: 12 }} tickLine={false} axisLine={false} />
                    <Tooltip
                      {...tooltipStyle}
                      cursor={{ fill: '#f1f5f9' }}
                      labelFormatter={(l) => `Confianza ${l} %`}
                      formatter={(v) => [v, 'Documentos']}
                    />
                    <Bar dataKey="count" fill={SERIES_1} radius={[4, 4, 0, 0]} />
                    {thresholdLabel && (
                      <ReferenceLine
                        x={thresholdLabel}
                        stroke={REFERENCE_INK}
                        strokeWidth={1.5}
                        strokeDasharray="6 4"
                        label={{ value: `Umbral ${pct(threshold)}`, position: 'top', fill: REFERENCE_INK, fontSize: 11 }}
                      />
                    )}
                  </BarChart>
                </ResponsiveContainer>
              </ChartCard>

              <ChartCard
                title="Estado del procesamiento"
                subtitle="Documentos por estado del pipeline"
                table={
                  <DataTable
                    head={['Estado', 'Documentos']}
                    rows={Object.entries(stats.by_status).map(([s, n]) => [STATUS_LABELS[s as keyof typeof STATUS_LABELS], n])}
                  />
                }
              >
                <ul className="flex flex-col gap-3 py-2">
                  {Object.entries(stats.by_status).map(([status, count]) => {
                    const share = stats.total_documents ? count / stats.total_documents : 0
                    return (
                      <li key={status}>
                        <div className="flex justify-between text-sm">
                          <span className="text-slate-700">{STATUS_LABELS[status as keyof typeof STATUS_LABELS]}</span>
                          <span className="text-slate-500 tabular-nums">
                            {count} · {pct(share)}
                          </span>
                        </div>
                        <div className="mt-1 h-2 rounded-full bg-slate-100">
                          {count > 0 && (
                            <div className="h-2 rounded-full bg-slate-500" style={{ width: `${Math.max(2, share * 100)}%` }} />
                          )}
                        </div>
                      </li>
                    )
                  })}
                </ul>
              </ChartCard>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
