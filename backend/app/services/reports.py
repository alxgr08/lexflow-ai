"""Excel / CSV exports built with pandas from the same filters as the document list."""

from io import BytesIO, StringIO

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import Document, ExtractedEntity, JobStatus, ProcessingJob, User
from app.services import analytics

MAX_ROWS = 10_000
STATUS_ES = {"pending": "Pendiente", "processing": "Procesando", "completed": "Completado", "error": "Error"}
ENTITY_ES = {
    "person": "Persona", "organization": "Organización", "date": "Fecha", "amount": "Monto",
    "case_number": "Expediente", "email": "Correo", "reference": "Referencia",
}
HEADER_FILL = PatternFill("solid", fgColor="0B1C3F")
DOCUMENT_COLUMNS = [
    "ID", "Título", "Archivo", "Categoría", "Confianza del modelo", "Revisión manual", "Pendiente de revisión",
    "Estado", "Páginas", "Tamaño (KB)", "Escaneado", "Datos extraídos", "Tiempo de procesamiento (ms)",
    "Propietario", "Cargado (hora de Lima)", "Procesado (hora de Lima)",
]


def _documents(db: Session, stmt: Select) -> list[Document]:
    return list(db.scalars(stmt.order_by(Document.created_at.desc(), Document.id.desc()).limit(MAX_ROWS)))


def _durations(db: Session, ids: list[int]) -> dict[int, int]:
    if not ids:
        return {}
    latest = (
        select(func.max(ProcessingJob.id))
        .where(ProcessingJob.document_id.in_(ids), ProcessingJob.status == JobStatus.COMPLETED)
        .group_by(ProcessingJob.document_id)
    )
    return dict(
        db.execute(select(ProcessingJob.document_id, ProcessingJob.duration_ms).where(ProcessingJob.id.in_(latest))).all()
    )


def _local(dt) -> pd.Timestamp | None:  # noqa: ANN001
    """UTC timestamp -> naive Lima time (Excel has no time zones). SQLite returns naive UTC values."""
    if dt is None:
        return None
    ts = pd.Timestamp(dt)
    ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts
    return ts.tz_convert("America/Lima").tz_localize(None)


def documents_frame(db: Session, stmt: Select) -> pd.DataFrame:
    docs = _documents(db, stmt)
    durations = _durations(db, [d.id for d in docs])
    entity_counts = dict(
        db.execute(
            select(ExtractedEntity.document_id, func.count())
            .where(ExtractedEntity.document_id.in_([d.id for d in docs]), ExtractedEntity.dismissed.is_(False))
            .group_by(ExtractedEntity.document_id)
        ).all()
    ) if docs else {}
    rows = []
    for d in docs:
        c = d.classification
        rows.append({
            "ID": d.id,
            "Título": d.title,
            "Archivo": d.filename,
            "Categoría": d.category.name if d.category else "",
            "Confianza del modelo": c.confidence if c and not c.manually_corrected else None,
            "Revisión manual": "Sí" if c and c.manually_corrected else "No",
            "Pendiente de revisión": "Sí" if d.needs_review else "No",
            "Estado": STATUS_ES.get(d.status, d.status),
            "Páginas": d.page_count,
            "Tamaño (KB)": round(d.file_size / 1024, 1),
            "Escaneado": "Sí" if d.is_scanned else "No",
            "Datos extraídos": entity_counts.get(d.id, 0),
            "Tiempo de procesamiento (ms)": durations.get(d.id),
            "Propietario": d.owner.name,
            "Cargado (hora de Lima)": _local(d.created_at),
            "Procesado (hora de Lima)": _local(d.processed_at),
        })
    return pd.DataFrame(rows, columns=DOCUMENT_COLUMNS)


def entities_frame(db: Session, stmt: Select) -> pd.DataFrame:
    ids = select(stmt.with_only_columns(Document.id).order_by(None).limit(MAX_ROWS).subquery().c.id)
    rows = db.execute(
        select(Document.id, Document.title, ExtractedEntity)
        .join(ExtractedEntity, ExtractedEntity.document_id == Document.id)
        .where(Document.id.in_(ids), ExtractedEntity.dismissed.is_(False))
        .order_by(Document.id, ExtractedEntity.entity_type, ExtractedEntity.page_number)
    ).all()
    return pd.DataFrame(
        [
            {
                "ID documento": doc_id,
                "Documento": title,
                "Tipo": ENTITY_ES.get(e.entity_type, e.entity_type),
                "Valor": e.value,
                "Valor normalizado": e.normalized_value,
                "Página": e.page_number,
                "Apariciones": e.occurrences,
                "Origen": "Usuario" if e.source == "user" else "Automático",
                "Verificado": "Sí" if e.verified else "No",
            }
            for doc_id, title, e in rows
        ],
        columns=["ID documento", "Documento", "Tipo", "Valor", "Valor normalizado", "Página", "Apariciones", "Origen", "Verificado"],
    )


def indicators_frame(db: Session, user: User, filters: analytics.DashboardFilters) -> tuple[pd.DataFrame, pd.DataFrame]:
    conds = analytics.conditions(user, filters)
    s = analytics.stats(db, conds)
    rate = s["auto_classification_rate"]
    indicators = pd.DataFrame(
        [
            ("Total de documentos", s["total_documents"]),
            ("Procesados", s["completed"]),
            ("Pendientes o en proceso", s["pending"]),
            ("Con errores", s["errors"]),
            ("Pendientes de revisión de categoría", s["needs_review"]),
            ("Clasificados automáticamente", s["auto_classified"]),
            ("Tasa de clasificación automática", f"{rate:.1%}" if rate is not None else "—"),
            ("Documentos revisados manualmente", s["manually_reviewed"]),
            ("Tiempo promedio de procesamiento (ms)", s["avg_processing_ms"] if s["avg_processing_ms"] is not None else "—"),
            ("Páginas procesadas", s["total_pages"]),
            ("Datos extraídos", s["extracted_entities"]),
        ],
        columns=["Indicador", "Valor"],
    )
    categories = pd.DataFrame(
        [(c["name"], c["count"]) for c in analytics.by_category(db, conds)], columns=["Categoría", "Documentos"]
    )
    return indicators, categories


def _format_sheet(ws) -> None:  # noqa: ANN001
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"
    if ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions
    for column in ws.columns:
        width = max(len(str(c.value)) if c.value is not None else 0 for c in column)
        ws.column_dimensions[get_column_letter(column[0].column)].width = min(max(width + 2, 10), 60)


def build_excel(db: Session, user: User, stmt: Select, filters: analytics.DashboardFilters) -> bytes:
    documents = documents_frame(db, stmt)
    entities = entities_frame(db, stmt)
    indicators, categories = indicators_frame(db, user, filters)
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, frame in (
            ("Documentos", documents),
            ("Datos extraídos", entities),
            ("Indicadores", indicators),
            ("Por categoría", categories),
        ):
            frame.to_excel(writer, sheet_name=name, index=False)
            ws = writer.sheets[name]
            if name == "Documentos" and not documents.empty:
                confidence_col = documents.columns.get_loc("Confianza del modelo") + 1
                for row in ws.iter_rows(min_row=2, min_col=confidence_col, max_col=confidence_col):
                    row[0].number_format = "0.0%"
                for col in ("Cargado (hora de Lima)", "Procesado (hora de Lima)"):
                    idx = documents.columns.get_loc(col) + 1
                    for row in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
                        row[0].number_format = "dd/mm/yyyy hh:mm"
            _format_sheet(ws)
    return buffer.getvalue()


def build_csv(db: Session, stmt: Select) -> bytes:
    buffer = StringIO()
    documents_frame(db, stmt).to_csv(buffer, index=False, date_format="%Y-%m-%d %H:%M")
    return buffer.getvalue().encode("utf-8-sig")  # BOM so Excel opens accents correctly
