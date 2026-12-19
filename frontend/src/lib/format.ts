import type { DocumentStatus } from './types'

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function formatDateTime(iso: string | null): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('es-PE', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export const STATUS_LABELS: Record<DocumentStatus, string> = {
  pending: 'Pendiente',
  processing: 'Procesando',
  completed: 'Completado',
  error: 'Error',
}

export const ACTION_LABELS: Record<string, string> = {
  'user.register': 'Registro de usuario',
  'user.login': 'Inicio de sesión',
  'document.upload': 'Carga de documento',
  'document.update': 'Edición de metadatos',
  'document.delete': 'Eliminación de documento',
  'document.process': 'Procesamiento',
  'document.reprocess': 'Reprocesamiento solicitado',
  'document.classify': 'Clasificación ejecutada',
  'classification.correct': 'Revisión de categoría',
  'entity.review': 'Revisión de datos extraídos',
  'report.export': 'Exportación de reporte',
}

export const ENTITY_LABELS: Record<string, string> = {
  person: 'Personas',
  organization: 'Organizaciones',
  date: 'Fechas',
  amount: 'Montos',
  case_number: 'Expedientes',
  email: 'Correos',
  reference: 'Referencias',
}

export const ENTITY_ORDER = ['case_number', 'person', 'organization', 'date', 'amount', 'reference', 'email'] as const

export function isInProgress(status: DocumentStatus): boolean {
  return status === 'pending' || status === 'processing'
}
