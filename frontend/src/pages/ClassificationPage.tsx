import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, BrainCircuit, CheckCircle2, XCircle } from 'lucide-react'
import { useToast } from '../components/Toast'
import { EmptyState, PageHeader, Spinner } from '../components/ui'
import { api, ApiError } from '../lib/api'
import { formatDateTime } from '../lib/format'
import type { Category, Evaluation, ModelMetrics } from '../lib/types'

const pct = (v: number | null | undefined, digits = 1) => (v == null ? '—' : `${(v * 100).toFixed(digits)} %`)

const SHORT_LABELS: Record<string, string> = {
  acta: 'Acta',
  administrativo: 'Admin.',
  contrato: 'Contrato',
  informe: 'Informe',
  otros: 'Otros',
  resolucion: 'Resol.',
  solicitud_arbitraje: 'Sol. arb.',
  solicitud_conciliacion: 'Sol. conc.',
}

// Sequential single-hue ramp (light -> dark) for the confusion matrix cells.
const RAMP = ['bg-white', 'bg-blue-50', 'bg-blue-100', 'bg-blue-200', 'bg-blue-300', 'bg-blue-500', 'bg-blue-700']

function rampClass(share: number): string {
  if (share === 0) return RAMP[0]
  const index = Math.min(RAMP.length - 1, 1 + Math.floor(share * (RAMP.length - 1)))
  return RAMP[index]
}

function StatTile({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div className="card p-4">
      <p className="text-xs font-semibold tracking-wide text-slate-500 uppercase">{label}</p>
      <p className="mt-1 text-3xl font-bold text-slate-800 tabular-nums">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{hint}</p>
    </div>
  )
}

function ConfusionMatrix({ evaluation, labels, nameOf }: { evaluation: Evaluation; labels: string[]; nameOf: (s: string) => string }) {
  return (
    <div className="overflow-x-auto">
      <table className="text-xs" aria-label="Matriz de confusión">
        <thead>
          <tr>
            <th className="p-1 text-left font-semibold text-slate-500">Real ↓ / Predicho →</th>
            {labels.map((l) => (
              <th key={l} className="w-16 p-1 text-center font-semibold whitespace-nowrap text-slate-600" title={nameOf(l)}>
                {SHORT_LABELS[l] ?? nameOf(l)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {evaluation.confusion_matrix.map((row, i) => {
            const total = row.reduce((a, b) => a + b, 0) || 1
            return (
              <tr key={labels[i]}>
                <th className="max-w-40 truncate p-1 pr-2 text-left font-semibold text-slate-600" title={nameOf(labels[i])}>
                  {nameOf(labels[i])}
                </th>
                {row.map((count, j) => {
                  const share = count / total
                  const label = `Real: ${nameOf(labels[i])} → Predicho: ${nameOf(labels[j])}: ${count} documentos (${pct(share, 0)} de la fila)`
                  return (
                    <td key={labels[j]} className="p-0.5">
                      <div
                        className={`flex h-10 items-center justify-center rounded tabular-nums ring-1 ring-slate-100 ${rampClass(share)} ${
                          share >= 0.5 ? 'font-semibold text-white' : 'text-slate-700'
                        } ${i === j ? 'outline-2 outline-offset-[-2px] outline-slate-800/30' : ''}`}
                        title={label}
                        aria-label={label}
                      >
                        {count || ''}
                      </div>
                    </td>
                  )
                })}
              </tr>
            )
          })}
        </tbody>
      </table>
      <p className="mt-2 text-xs text-slate-500">
        La intensidad del color indica la proporción de cada fila (categoría real). La diagonal son aciertos.
      </p>
    </div>
  )
}

export default function ClassificationPage() {
  const { notify } = useToast()
  const [metrics, setMetrics] = useState<ModelMetrics | null>(null)
  const [categories, setCategories] = useState<Category[]>([])
  const [pending, setPending] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .modelMetrics()
      .then(setMetrics)
      .catch((err) => setError(err instanceof ApiError ? err.message : 'No se pudo cargar las métricas'))
    api.categories().then(setCategories).catch(() => setCategories([]))
    api
      .listDocuments({ needs_review: 'true', status: 'completed', page_size: 1 })
      .then((r) => setPending(r.total))
      .catch(() => notify('error', 'No se pudo contar los documentos pendientes'))
  }, [notify])

  const nameOf = (slug: string) => categories.find((c) => c.slug === slug)?.name ?? slug

  return (
    <div>
      <PageHeader
        icon={<BrainCircuit className="h-6 w-6" />}
        title="Clasificación documental"
        subtitle="Modelo TF-IDF + Logistic Regression: evaluación y revisión"
        action={
          <Link to="/documentos?needs_review=true&status=completed" className="btn-primary">
            Revisar pendientes{pending != null && ` (${pending})`}
          </Link>
        }
      />

      {error ? (
        <EmptyState icon={<BrainCircuit className="h-8 w-8" />} title="Métricas no disponibles" text={error} />
      ) : !metrics ? (
        <Spinner />
      ) : (
        <div className="flex flex-col gap-4 p-4 sm:p-6">
          <div className="flex gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
            <AlertTriangle className="h-5 w-5 shrink-0" />
            <div>
              <p className="font-semibold">Prototipo entrenado con datos sintéticos</p>
              <ul className="mt-1 list-disc pl-5">
                {metrics.limitations.map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatTile
              label="Exactitud (plantillas no vistas)"
              value={pct(metrics.evaluations.unseen_templates.accuracy)}
              hint={`±${pct(metrics.evaluations.unseen_templates.fold_accuracy_std)} entre 4 pliegues · métrica principal`}
            />
            <StatTile
              label="F1 macro (plantillas no vistas)"
              value={pct(metrics.evaluations.unseen_templates.macro_f1)}
              hint={`Precisión ${pct(metrics.evaluations.unseen_templates.macro_precision)} · Recall ${pct(metrics.evaluations.unseen_templates.macro_recall)}`}
            />
            <StatTile
              label="Exactitud (división aleatoria)"
              value={pct(metrics.evaluations.random_split.accuracy)}
              hint="Mismas plantillas en entrenamiento y prueba: optimista"
            />
            <StatTile
              label="Dataset"
              value={metrics.dataset.documents.toLocaleString('es-PE')}
              hint={`${metrics.labels.length} categorías · ${metrics.dataset.templates} plantillas · ${metrics.dataset.vocabulary_size.toLocaleString('es-PE')} términos`}
            />
          </div>

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-5">
            <div className="card p-4 xl:col-span-3">
              <h2 className="mb-3 font-semibold text-slate-800">Matriz de confusión — plantillas no vistas</h2>
              <ConfusionMatrix evaluation={metrics.evaluations.unseen_templates} labels={metrics.labels} nameOf={nameOf} />
            </div>

            <div className="card p-4 xl:col-span-2">
              <h2 className="mb-1 font-semibold text-slate-800">Umbral de revisión</h2>
              <p className="mb-3 text-xs text-slate-500">
                Si la confianza es menor que el umbral, el documento queda pendiente de revisión humana. Umbral actual:{' '}
                <strong>{metrics.review_threshold}</strong>.
              </p>
              <table className="w-full text-left text-sm">
                <thead className="text-xs font-semibold tracking-wide text-slate-500 uppercase">
                  <tr>
                    <th className="py-2">Umbral</th>
                    <th className="py-2 text-right">Automáticos</th>
                    <th className="py-2 text-right">Exactitud automáticos</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {metrics.evaluations.unseen_templates.threshold_analysis.map((t) => (
                    <tr
                      key={t.threshold}
                      className={t.threshold === metrics.review_threshold ? 'bg-blue-50 font-semibold' : ''}
                    >
                      <td className="py-2">{t.threshold.toFixed(1)}</td>
                      <td className="py-2 text-right tabular-nums">{pct(t.coverage, 0)}</td>
                      <td className="py-2 text-right tabular-nums">{pct(t.accuracy_above)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-3 text-xs text-slate-500">
                Confianza media en aciertos: {pct(metrics.evaluations.unseen_templates.mean_confidence_correct, 0)} · en
                errores: {pct(metrics.evaluations.unseen_templates.mean_confidence_wrong, 0)}
              </p>
            </div>
          </div>

          <div className="card overflow-hidden">
            <h2 className="px-4 pt-4 font-semibold text-slate-800">Métricas por categoría — plantillas no vistas</h2>
            <div className="overflow-x-auto">
              <table className="mt-2 w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold tracking-wide text-slate-500 uppercase">
                  <tr>
                    <th className="px-4 py-3">Categoría</th>
                    <th className="px-4 py-3 text-right">Precisión</th>
                    <th className="px-4 py-3 text-right">Recall</th>
                    <th className="px-4 py-3">F1</th>
                    <th className="px-4 py-3 text-right">Soporte</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {metrics.evaluations.unseen_templates.per_class.map((c) => (
                    <tr key={c.label}>
                      <td className="px-4 py-3 font-medium text-slate-800">{nameOf(c.label)}</td>
                      <td className="px-4 py-3 text-right tabular-nums">{pct(c.precision)}</td>
                      <td className="px-4 py-3 text-right tabular-nums">{pct(c.recall)}</td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <div className="h-2 w-32 rounded-full bg-slate-100">
                            <div className="h-2 rounded-full bg-blue-600" style={{ width: `${c.f1 * 100}%` }} />
                          </div>
                          <span className="tabular-nums">{pct(c.f1)}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">{c.support}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card p-4 text-sm text-slate-600">
            <h2 className="mb-2 font-semibold text-slate-800">Modelo en uso</h2>
            <p className="flex items-center gap-2">
              {metrics.model_loaded ? (
                <CheckCircle2 className="h-4 w-4 text-green-600" />
              ) : (
                <XCircle className="h-4 w-4 text-red-600" />
              )}
              <span className="font-mono text-xs">{metrics.model_version}</span>
              {metrics.model_loaded ? 'cargado' : 'no cargado'}
            </p>
            <p className="mt-1">{metrics.algorithm}</p>
            <p className="mt-1">
              Regularización alpha = {metrics.hyperparameters.alpha} ({metrics.hyperparameters.selection}). Entrenado el{' '}
              {formatDateTime(metrics.trained_at)}
            </p>
            <p className="mt-2 text-xs text-slate-500">{metrics.evaluations.unseen_templates.description}</p>
          </div>
        </div>
      )}
    </div>
  )
}
