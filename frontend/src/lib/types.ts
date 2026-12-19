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

export interface Classification {
  id: number
  category: Category | null
  confidence: number | null
  top_predictions: { slug: string; confidence: number }[] | null
  model_version: string
  manually_corrected: boolean
  created_at: string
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
  needs_review: boolean
  error_message: string | null
  category: Category | null
  classification: Classification | null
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
  classifications: Classification[]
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
  needs_review?: string
  sort?: string
  order?: 'asc' | 'desc'
  page?: number
  page_size?: number
}

export interface ClassMetrics {
  label: string
  precision: number
  recall: number
  f1: number
  support: number
}

export interface ThresholdRow {
  threshold: number
  coverage: number
  accuracy_above: number | null
  accuracy_below: number | null
}

export interface Evaluation {
  description: string
  samples: number
  accuracy: number
  macro_precision: number
  macro_recall: number
  macro_f1: number
  log_loss: number
  per_class: ClassMetrics[]
  confusion_matrix: number[][]
  threshold_analysis: ThresholdRow[]
  mean_confidence_correct: number | null
  mean_confidence_wrong: number | null
  fold_accuracy_mean?: number
  fold_accuracy_std?: number
}

export interface ModelMetrics {
  model_version: string
  trained_at: string
  algorithm: string
  hyperparameters: { alpha: number; selection: string }
  dataset: { documents: number; templates: number; synthetic: boolean; vocabulary_size: number; class_counts: Record<string, number> }
  labels: string[]
  evaluations: { unseen_templates: Evaluation; random_split: Evaluation }
  limitations: string[]
  model_loaded: boolean
  review_threshold: number
}
export type EntityType = 'person' | 'organization' | 'date' | 'amount' | 'case_number' | 'email' | 'reference'

export interface ExtractedEntity {
  id: number
  document_id: number
  entity_type: EntityType
  value: string
  normalized_value: string
  page_number: number | null
  occurrences: number
  source: 'auto' | 'user'
  verified: boolean
}

export interface DashboardFilters {
  date_from?: string
  date_to?: string
  category_id?: string
  status?: string
  owner_id?: string
}

export interface DashboardStats {
  total_documents: number
  completed: number
  pending: number
  errors: number
  by_status: Record<DocumentStatus, number>
  needs_review: number
  auto_classified: number
  auto_classification_rate: number | null
  manually_reviewed: number
  avg_processing_ms: number | null
  processing_jobs: number
  total_pages: number
  total_bytes: number
  extracted_entities: number
  review_threshold: number
}

export interface CategoryCount {
  category_id: number | null
  slug: string
  name: string
  count: number
}

export interface TimelinePoint {
  period: string
  uploaded: number
  processed: number
}

export interface ConfidenceBin {
  from: number
  to: number
  count: number
}

export interface UserSummary {
  id: number
  name: string
  email: string
}
