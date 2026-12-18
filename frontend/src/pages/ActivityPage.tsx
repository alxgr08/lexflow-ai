import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Activity, CheckCircle2, XCircle } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { useToast } from '../components/Toast'
import { EmptyState, PageHeader, Pagination, Spinner } from '../components/ui'
import { api, ApiError } from '../lib/api'
import { ACTION_LABELS, formatDateTime } from '../lib/format'
import type { ActivityItem, Paginated } from '../lib/types'

const PAGE_SIZE = 20

export default function ActivityPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const [page, setPage] = useState(1)
  const [data, setData] = useState<Paginated<ActivityItem> | null>(null)

  useEffect(() => {
    api
      .activity(page, PAGE_SIZE)
      .then(setData)
      .catch((err) => {
        notify('error', err instanceof ApiError ? err.message : 'No se pudo cargar la actividad')
        setData({ items: [], total: 0, page, page_size: PAGE_SIZE })
      })
  }, [page, notify])

  const isAdmin = user?.role === 'admin'

  return (
    <div>
      <PageHeader
        icon={<Activity className="h-6 w-6" />}
        title="Actividad"
        subtitle={isAdmin ? 'Auditoría de eventos de todos los usuarios' : 'Historial de tus acciones'}
      />
      <div className="p-4 sm:p-6">
        <div className="card overflow-hidden">
          {!data ? (
            <Spinner />
          ) : data.items.length === 0 ? (
            <EmptyState icon={<Activity className="h-8 w-8" />} title="Sin actividad" text="Aún no hay eventos registrados." />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-50 text-xs font-semibold tracking-wide text-slate-500 uppercase">
                    <tr>
                      <th className="px-4 py-3">Fecha</th>
                      {isAdmin && <th className="px-4 py-3">Usuario</th>}
                      <th className="px-4 py-3">Acción</th>
                      <th className="px-4 py-3">Recurso</th>
                      <th className="px-4 py-3">Resultado</th>
                      <th className="px-4 py-3">Detalle</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.items.map((a) => (
                      <tr key={a.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3 whitespace-nowrap text-slate-600">{formatDateTime(a.created_at)}</td>
                        {isAdmin && <td className="px-4 py-3 text-slate-700">{a.user_name ?? '—'}</td>}
                        <td className="px-4 py-3 font-medium text-slate-800">{ACTION_LABELS[a.action] ?? a.action}</td>
                        <td className="px-4 py-3 text-slate-600">
                          {a.resource_type === 'document' && a.resource_id && a.action !== 'document.delete' ? (
                            <Link to={`/documentos/${a.resource_id}`} className="text-blue-700 hover:underline">
                              Documento #{a.resource_id}
                            </Link>
                          ) : a.resource_id ? (
                            `${a.resource_type} #${a.resource_id}`
                          ) : (
                            '—'
                          )}
                        </td>
                        <td className="px-4 py-3">
                          {a.result === 'success' ? (
                            <span className="inline-flex items-center gap-1 text-green-700">
                              <CheckCircle2 className="h-4 w-4" /> Éxito
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-red-700">
                              <XCircle className="h-4 w-4" /> Fallo
                            </span>
                          )}
                        </td>
                        <td className="max-w-xs truncate px-4 py-3 text-slate-500" title={a.detail ?? ''}>
                          {a.detail ?? ''}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />
            </>
          )}
        </div>
      </div>
    </div>
  )
}
