import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Check, CheckCircle2, Loader2, Pencil, Plus, Tags, Trash2, User, X } from 'lucide-react'
import { api, ApiError } from '../lib/api'
import { ENTITY_LABELS, ENTITY_ORDER } from '../lib/format'
import type { EntityType, ExtractedEntity } from '../lib/types'
import { useToast } from './Toast'
import { EmptyState, Spinner } from './ui'

function EntityRow({
  entity,
  onGoToPage,
  onChanged,
}: {
  entity: ExtractedEntity
  onGoToPage: (page: number) => void
  onChanged: () => Promise<void>
}) {
  const { notify } = useToast()
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(entity.value)
  const [busy, setBusy] = useState(false)

  const run = async (action: () => Promise<unknown>, message: string) => {
    setBusy(true)
    try {
      await action()
      await onChanged()
      setEditing(false)
      notify('success', message)
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'No se pudo guardar el cambio')
    } finally {
      setBusy(false)
    }
  }

  const save = (e: FormEvent) => {
    e.preventDefault()
    if (value.trim() && value.trim() !== entity.value) {
      void run(() => api.updateEntity(entity.id, { value: value.trim() }), 'Dato corregido')
    } else {
      setEditing(false)
    }
  }

  if (editing) {
    return (
      <li className="py-2">
        <form className="flex gap-2" onSubmit={save}>
          <input
            className="input py-1.5"
            value={value}
            maxLength={500}
            autoFocus
            aria-label={`Corregir ${entity.value}`}
            onChange={(e) => setValue(e.target.value)}
          />
          <button type="submit" className="btn-primary shrink-0 px-3 py-1.5" disabled={busy} aria-label="Guardar">
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
          </button>
          <button
            type="button"
            className="btn-secondary shrink-0 px-3 py-1.5"
            onClick={() => {
              setValue(entity.value)
              setEditing(false)
            }}
            aria-label="Cancelar"
          >
            <X className="h-4 w-4" />
          </button>
        </form>
      </li>
    )
  }

  // Normalization adds information only where the format changes (ISO date, currency + amount).
  const showNormalized = entity.entity_type === 'date' || entity.entity_type === 'amount'
  return (
    <li className="group flex items-start justify-between gap-3 py-2">
      <div className="min-w-0">
        <p className="flex flex-wrap items-center gap-1.5 text-sm font-medium break-words text-slate-800">
          {entity.value}
          {entity.verified && (
            <span title={entity.source === 'user' ? 'Añadido o corregido por un usuario' : 'Verificado'}>
              {entity.source === 'user' ? (
                <User className="h-3.5 w-3.5 text-blue-600" />
              ) : (
                <CheckCircle2 className="h-3.5 w-3.5 text-green-600" />
              )}
            </span>
          )}
        </p>
        <p className="flex flex-wrap gap-x-2 text-xs text-slate-500">
          {showNormalized && <span className="font-mono">{entity.normalized_value}</span>}
          {entity.page_number != null && (
            <button className="text-blue-600 hover:underline" onClick={() => onGoToPage(entity.page_number!)}>
              pág. {entity.page_number}
            </button>
          )}
          {entity.occurrences > 1 && <span>{entity.occurrences} apariciones</span>}
        </p>
      </div>
      <div className="flex shrink-0 gap-0.5 opacity-100 sm:opacity-0 sm:group-focus-within:opacity-100 sm:group-hover:opacity-100">
        {!entity.verified && (
          <button
            className="rounded p-1.5 text-slate-500 hover:bg-green-50 hover:text-green-700"
            disabled={busy}
            onClick={() => run(() => api.updateEntity(entity.id, { verified: true }), 'Dato verificado')}
            title="Marcar como correcto"
            aria-label={`Verificar ${entity.value}`}
          >
            <Check className="h-4 w-4" />
          </button>
        )}
        <button
          className="rounded p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
          disabled={busy}
          onClick={() => setEditing(true)}
          title="Corregir"
          aria-label={`Corregir ${entity.value}`}
        >
          <Pencil className="h-4 w-4" />
        </button>
        <button
          className="rounded p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-700"
          disabled={busy}
          onClick={() => run(() => api.deleteEntity(entity.id), 'Dato descartado')}
          title="Descartar (no volverá a aparecer al reprocesar)"
          aria-label={`Descartar ${entity.value}`}
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>
    </li>
  )
}

function AddEntityForm({ documentId, onAdded }: { documentId: number; onAdded: () => Promise<void> }) {
  const { notify } = useToast()
  const [open, setOpen] = useState(false)
  const [type, setType] = useState<EntityType>('person')
  const [value, setValue] = useState('')
  const [page, setPage] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    try {
      await api.addEntity(documentId, { entity_type: type, value: value.trim(), page_number: page ? Number(page) : null })
      await onAdded()
      setValue('')
      setPage('')
      setOpen(false)
      notify('success', 'Dato añadido')
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'No se pudo añadir el dato')
    } finally {
      setBusy(false)
    }
  }

  if (!open) {
    return (
      <button className="btn-secondary" onClick={() => setOpen(true)}>
        <Plus className="h-4 w-4" />
        Añadir dato
      </button>
    )
  }
  return (
    <form className="flex flex-wrap items-end gap-2 rounded-lg bg-slate-50 p-3" onSubmit={submit}>
      <div>
        <label className="label" htmlFor="entity-type">
          Tipo
        </label>
        <select id="entity-type" className="input" value={type} onChange={(e) => setType(e.target.value as EntityType)}>
          {ENTITY_ORDER.map((t) => (
            <option key={t} value={t}>
              {ENTITY_LABELS[t]}
            </option>
          ))}
        </select>
      </div>
      <div className="min-w-48 flex-1">
        <label className="label" htmlFor="entity-value">
          Valor
        </label>
        <input
          id="entity-value"
          className="input"
          value={value}
          maxLength={500}
          required
          onChange={(e) => setValue(e.target.value)}
        />
      </div>
      <div className="w-24">
        <label className="label" htmlFor="entity-page">
          Página
        </label>
        <input id="entity-page" className="input" type="number" min={1} value={page} onChange={(e) => setPage(e.target.value)} />
      </div>
      <button type="submit" className="btn-primary" disabled={busy || !value.trim()}>
        {busy && <Loader2 className="h-4 w-4 animate-spin" />}
        Añadir
      </button>
      <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>
        Cancelar
      </button>
    </form>
  )
}

export default function EntitiesPanel({
  documentId,
  version,
  ready,
  onGoToPage,
}: {
  documentId: number
  /** Changes when the document is reprocessed, to reload the entities. */
  version: string
  ready: boolean
  onGoToPage: (page: number) => void
}) {
  const [entities, setEntities] = useState<ExtractedEntity[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      setEntities(await api.listEntities(documentId))
      setError(null)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'No se pudieron cargar los datos')
    }
  }, [documentId])

  useEffect(() => {
    if (ready) void load()
  }, [load, ready, version])

  if (!ready) return <Spinner label="Extrayendo datos…" />
  if (error) return <p className="p-6 text-sm text-red-600">{error}</p>
  if (!entities) return <Spinner />

  const groups = ENTITY_ORDER.map((type) => ({ type, items: entities.filter((e) => e.entity_type === type) })).filter(
    (g) => g.items.length > 0,
  )
  const verified = entities.filter((e) => e.verified).length

  return (
    <div className="flex flex-col gap-4 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-slate-600">
          {entities.length} datos · {verified} verificados
        </p>
        <AddEntityForm documentId={documentId} onAdded={load} />
      </div>

      {groups.length === 0 ? (
        <EmptyState
          icon={<Tags className="h-8 w-8" />}
          title="Sin datos detectados"
          text="No se encontraron fechas, montos, expedientes ni nombres. Puedes añadirlos manualmente."
        />
      ) : (
        <div className="grid grid-cols-1 items-start gap-4 md:grid-cols-2">
          {groups.map((g) => (
            <section key={g.type} className="rounded-lg border border-slate-200 px-3 pt-2">
              <h3 className="flex items-center justify-between text-xs font-semibold tracking-wide text-slate-500 uppercase">
                {ENTITY_LABELS[g.type]}
                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-slate-600">{g.items.length}</span>
              </h3>
              <ul className="divide-y divide-slate-100">
                {g.items.map((e) => (
                  <EntityRow key={e.id} entity={e} onGoToPage={onGoToPage} onChanged={load} />
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
      <p className="text-xs text-slate-400">
        Extracción automática con expresiones regulares y un modelo de NER (spaCy). Verifica los datos antes de usarlos.
      </p>
    </div>
  )
}
