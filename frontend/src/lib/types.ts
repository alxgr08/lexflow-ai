export type Role = 'admin' | 'user'

export interface User {
  id: number
  name: string
  email: string
  role: Role
  created_at: string
}

export interface TokenResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: User
}

export type DocumentStatus = 'pending' | 'processing' | 'completed' | 'error'

export interface Category {
  id: number
  slug: string
  name: string
  description: string | null
}

export interface DocumentItem {
  id: number
  title: string
  filename: string
  description: string | null
  file_size: number
  file_hash: string
  page_count: number | null
  status: DocumentStatus
  is_scanned: boolean
  error_message: string | null
  category: Category | null
  owner: { id: number; name: string }
  created_at: string
  updated_at: string
  processed_at: string | null
}

export interface DocumentPage {
  page_number: number
  text: string
  char_count: number
  needs_ocr: boolean
}

export interface ProcessingJob {
  id: number
  status: 'running' | 'completed' | 'failed'
  attempts: number
  error_message: string | null
  started_at: string | null
  completed_at: string | null
  duration_ms: number | null
}

export interface DocumentDetail extends DocumentItem {
  pages: DocumentPage[]
  jobs: ProcessingJob[]
}

export interface Paginated<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface UploadItemResult {
  filename: string
  status: 'created' | 'duplicate' | 'rejected'
  message: string
  document: DocumentItem | null
}

export interface UploadResponse {
  results: UploadItemResult[]
  created: number
  duplicates: number
  rejected: number
}

export interface ActivityItem {
  id: number
  user_id: number | null
  user_name: string | null
  action: string
  resource_type: string | null
  resource_id: number | null
  result: 'success' | 'failure'
  detail: string | null
  created_at: string
}

export interface DocumentFilters {
  q?: string
  category_id?: string
  status?: string
  date_from?: string
  date_to?: string
  sort?: string
  order?: 'asc' | 'desc'
  page?: number
  page_size?: number
}
