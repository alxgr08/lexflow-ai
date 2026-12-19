import type {
  ActivityItem,
  Category,
  CategoryCount,
  Classification,
  ConfidenceBin,
  DashboardFilters,
  DashboardStats,
  DocumentDetail,
  DocumentFilters,
  DocumentItem,
  EntityType,
  ExtractedEntity,
  ModelMetrics,
  Paginated,
  TimelinePoint,
  TokenResponse,
  UploadResponse,
  User,
  UserSummary,
} from './types'

const BASE: string = import.meta.env.VITE_API_URL ?? ''
const TOKEN_KEY = 'lexflow.token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

/** Fired when the backend rejects the session, so the app can log out. */
export const SESSION_EXPIRED_EVENT = 'lexflow:session-expired'

export class ApiError extends Error {
  status: number
  code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

interface RequestOptions {
  method?: string
  body?: unknown
  form?: FormData
  raw?: boolean
}

async function send(path: string, opts: RequestOptions = {}): Promise<Response> {
  const headers: Record<string, string> = {}
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`
  if (opts.body !== undefined) headers['Content-Type'] = 'application/json'

  let res: Response
  try {
    res = await fetch(`${BASE}${path}`, {
      method: opts.method ?? 'GET',
      headers,
      body: opts.form ?? (opts.body !== undefined ? JSON.stringify(opts.body) : undefined),
    })
  } catch {
    throw new ApiError(0, 'network', 'No se pudo conectar con el servidor. Verifica que el backend esté encendido.')
  }

  if (!res.ok) {
    let code = `http_${res.status}`
    let message = `Error ${res.status}`
    try {
      const data = await res.json()
      code = data?.error?.code ?? code
      message = data?.error?.message ?? message
      const firstDetail = data?.error?.details?.[0]
      if (firstDetail?.message) message = `${message}: ${firstDetail.message}`
    } catch {
      /* body without JSON */
    }
    if (res.status === 401 && token) window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
    throw new ApiError(res.status, code, message)
  }
  return res
}

async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const res = await send(path, opts)
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

export const api = {
  login: (email: string, password: string) =>
    request<TokenResponse>('/api/auth/login', { method: 'POST', body: { email, password } }),

  register: (name: string, email: string, password: string) =>
    request<TokenResponse>('/api/auth/register', { method: 'POST', body: { name, email, password } }),

  me: () => request<User>('/api/auth/me'),

  categories: () => request<Category[]>('/api/categories'),

  listDocuments: (filters: DocumentFilters) =>
    request<Paginated<DocumentItem>>(`/api/documents${query({ ...filters })}`),

  uploadDocuments: (files: File[]) => {
    const form = new FormData()
    files.forEach((file) => form.append('files', file))
    return request<UploadResponse>('/api/documents', { method: 'POST', form })
  },

  getDocument: (id: number) => request<DocumentDetail>(`/api/documents/${id}`),

  updateDocument: (id: number, data: { title?: string; description?: string | null }) =>
    request<DocumentItem>(`/api/documents/${id}`, { method: 'PATCH', body: data }),

  deleteDocument: (id: number) => request<void>(`/api/documents/${id}`, { method: 'DELETE' }),

  reprocessDocument: (id: number) =>
    request<DocumentItem>(`/api/documents/${id}/process`, { method: 'POST' }),

  classifyDocument: (id: number) =>
    request<Classification>(`/api/documents/${id}/classify`, { method: 'POST' }),

  correctClassification: (id: number, categoryId: number) =>
    request<Classification>(`/api/documents/${id}/classification`, {
      method: 'PATCH',
      body: { category_id: categoryId },
    }),

  modelMetrics: () => request<ModelMetrics>('/api/classification/metrics'),

  activity: (page: number, pageSize = 20) =>
    request<Paginated<ActivityItem>>(`/api/activity${query({ page, page_size: pageSize })}`),

  listEntities: (documentId: number) => request<ExtractedEntity[]>(`/api/documents/${documentId}/entities`),

  addEntity: (documentId: number, data: { entity_type: EntityType; value: string; page_number?: number | null }) =>
    request<ExtractedEntity>(`/api/documents/${documentId}/entities`, { method: 'POST', body: data }),

  updateEntity: (id: number, data: { entity_type?: EntityType; value?: string; verified?: boolean }) =>
    request<ExtractedEntity>(`/api/entities/${id}`, { method: 'PATCH', body: data }),

  deleteEntity: (id: number) => request<void>(`/api/entities/${id}`, { method: 'DELETE' }),

  dashboardStats: (f: DashboardFilters) => request<DashboardStats>(`/api/dashboard/stats${query({ ...f })}`),

  dashboardCategories: (f: DashboardFilters) =>
    request<CategoryCount[]>(`/api/dashboard/categories${query({ ...f })}`),

  dashboardTimeline: (f: DashboardFilters, granularity: 'day' | 'week' | 'month') =>
    request<TimelinePoint[]>(`/api/dashboard/timeline${query({ ...f, granularity })}`),

  dashboardConfidence: (f: DashboardFilters) =>
    request<ConfidenceBin[]>(`/api/dashboard/confidence${query({ ...f })}`),

  users: () => request<UserSummary[]>('/api/users'),

  /** Downloads an Excel or CSV report built from the given filters. */
  downloadReport: async (format: 'excel' | 'csv', filters: Record<string, string | undefined>): Promise<void> => {
    const res = await send(`/api/reports/${format}${query(filters)}`)
    const disposition = res.headers.get('Content-Disposition') ?? ''
    const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? `lexflow-reporte.${format === 'excel' ? 'xlsx' : 'csv'}`
    saveBlob(await res.blob(), filename)
  },

  /** Fetches the PDF with the auth header and returns a temporary object URL. */
  documentFileUrl: async (id: number): Promise<string> => {
    const res = await send(`/api/documents/${id}/file`)
    return URL.createObjectURL(await res.blob())
  },

  downloadDocument: async (id: number, filename: string): Promise<void> => {
    const res = await send(`/api/documents/${id}/download`)
    saveBlob(await res.blob(), filename)
  },
}

function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
