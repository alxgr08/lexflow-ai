import { useState } from 'react'
import { AlertCircle, BrainCircuit, CheckCircle2, Loader2, RefreshCw, UserCheck } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { formatDateTime } from '../lib/format'
import type { Category, DocumentDetail } from '../lib/types'
import { useToast } from './Toast'

function percent(value: number): string {
  return `${Math.round(value * 100)} %`
}

export function ConfidenceBadge({ confidence, needsReview }: { confidence: number | null; needsReview: boolean }) {
  if (confidence == null) return null
  return (
    <span
      className={`rounded-full px-1.5 py-0.5 text-[11px] font-semibold ${
        needsReview ? 'bg-amber-100 text-amber-800' : 'bg-green-100 text-green-800'
      }`}
      title="Confianza del modelo"
    >
      {percent(confidence)}
    </span>
  )
}

export default function ClassificationCard({
  doc,
  categories,
  onChanged,
}: {
  doc: DocumentDetail
  categories: Category[]
  onChanged: () => Promise<unknown>
}) {
  const { notify } = useToast()
  const [selected, setSelected] = useState('')
  const [busy, setBusy] = useState<'correct' | 'confirm' | 'classify' | null>(null)

  const current = doc.classification
  const lastPrediction = doc.classifications.find((c) => !c.manually_corrected) ?? null
  const nameOf = (slug: string) => categories.find((c) => c.slug === slug)?.name ?? slug
  const canClassify = doc.status === 'completed'

  const run = async (kind: 'correct' | 'confirm' | 'classify', action: () => Promise<unknown>, message: string) => {
    setBusy(kind)
    try {
      await action()
      await onChanged()
      setSelected('')
      notify('success', message)
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'No se pudo completar la acción')
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="card p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="flex items-center gap-2 font-semibold text-slate-800">
          <BrainCircuit className="h-5 w-5 text-blue-600" />
          Clasificación
        </h2>
        {doc.needs_review ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-700 ring-1 ring-amber-200">
            <AlertCircle className="h-3.5 w-3.5" /> Pendiente de revisión
          </span>
        ) : current?.manually_corrected ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700 ring-1 ring-blue-200">
            <UserCheck className="h-3.5 w-3.5" /> Revisado
          </span>
        ) : current ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-green-50 px-2.5 py-0.5 text-xs font-semibold text-green-700 ring-1 ring-green-200">
            <CheckCircle2 className="h-3.5 w-3.5" /> Automática
          </span>
        ) : null}
      </div>

      {doc.category ? (
        <p className="text-lg font-bold text-slate-800">{doc.category.name}</p>
      ) : (
        <p className="text-sm text-slate-500">
          {doc.status !== 'completed'
            ? 'Se clasificará al terminar el procesamiento.'
            : doc.is_scanned
              ? 'Sin texto suficiente para clasificar (documento escaneado). Asigna la categoría manualmente.'
              : 'Sin categoría asignada.'}
        </p>
      )}

      {lastPrediction && lastPrediction.confidence != null && (
        <div className="mt-3">
          <p className="mb-1.5 text-xs font-semibold tracking-wide text-slate-500 uppercase">
            Predicción del modelo {current?.manually_corrected && '(reemplazada por revisión manual)'}
          </p>
          <ul className="flex flex-col gap-1.5">
            {(lastPrediction.top_predictions ?? []).map((p, i) => (
              <li key={p.slug} className="text-sm">
                <div className="flex justify-between">
                  <span className={i === 0 ? 'font-semibold text-slate-800' : 'text-slate-600'}>{nameOf(p.slug)}</span>
                  <span className="text-slate-500 tabular-nums">{percent(p.confidence)}</span>
                </div>
                <div className="mt-0.5 h-1.5 rounded-full bg-slate-100">
                  <div
                    className={`h-1.5 rounded-full ${i === 0 ? 'bg-blue-600' : 'bg-slate-300'}`}
                    style={{ width: `${Math.max(2, p.confidence * 100)}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-slate-400">
            Modelo {lastPrediction.model_version} · {formatDateTime(lastPrediction.created_at)}
          </p>
        </div>
      )}

      {current?.manually_corrected && (
        <p className="mt-2 text-xs text-slate-500">Revisión manual: {formatDateTime(current.created_at)}</p>
      )}

      <div className="mt-4 flex flex-col gap-2 border-t border-slate-100 pt-3">
        {doc.needs_review && doc.category && (
          <button
            className="btn-primary"
            disabled={busy !== null}
            onClick={() =>
              run('confirm', () => api.correctClassification(doc.id, doc.category!.id), 'Categoría confirmada')
            }
          >
            {busy === 'confirm' ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
            Confirmar «{doc.category.name}»
          </button>
        )}
        <label className="label" htmlFor="correct-category">
          {doc.category ? 'Corregir categoría' : 'Asignar categoría'}
        </label>
        <div className="flex gap-2">
          <select
            id="correct-category"
            className="input"
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
          >
            <option value="">Selecciona…</option>
            {categories
              .filter((c) => c.id !== doc.category?.id)
              .map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
          </select>
          <button
            className="btn-secondary shrink-0"
            disabled={!selected || busy !== null}
            onClick={() =>
              run('correct', () => api.correctClassification(doc.id, Number(selected)), 'Categoría corregida')
            }
          >
            {busy === 'correct' && <Loader2 className="h-4 w-4 animate-spin" />}
            Guardar
          </button>
        </div>
        <button
          className="btn-secondary"
          disabled={!canClassify || busy !== null}
          onClick={() => run('classify', () => api.classifyDocument(doc.id), 'Documento reclasificado')}
          title="Volver a ejecutar el modelo sobre el texto extraído"
        >
          {busy === 'classify' ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
          Ejecutar modelo de nuevo
        </button>
        <p className="text-xs text-slate-400">
          Clasificación automática con un modelo de ML entrenado con datos sintéticos. Revisa los resultados marcados.
        </p>
      </div>
    </div>
  )
}
