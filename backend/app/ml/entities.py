"""Structured information extraction: regular expressions + spaCy NER.

- Dates, amounts, case numbers, e-mails and document references use regular
  expressions (precise and explainable for formats with a fixed shape).
- People and organizations use spaCy's Spanish NER, filtered by rules because the
  general-purpose model mislabels capitalized legal words ("PRIMERA", "Convenio").
"""

import logging
import re
import threading
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

logger = logging.getLogger(__name__)

SPACY_MODEL = "es_core_news_sm"


class EntityType:
    PERSON = "person"
    ORGANIZATION = "organization"
    DATE = "date"
    AMOUNT = "amount"
    CASE_NUMBER = "case_number"
    EMAIL = "email"
    REFERENCE = "reference"

    ALL = (PERSON, ORGANIZATION, DATE, AMOUNT, CASE_NUMBER, EMAIL, REFERENCE)


@dataclass(frozen=True)
class Entity:
    entity_type: str
    value: str
    normalized: str
    page_number: int


MONTHS = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}

EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}\b", re.IGNORECASE)
DATE_TEXT_RE = re.compile(
    r"\b(\d{1,2})\s+de\s+(" + "|".join(MONTHS) + r")\s+(?:de|del)\s+(\d{4})\b", re.IGNORECASE
)
DATE_NUM_RE = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b")
DATE_ISO_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")

_NUMBER = r"\d{1,3}(?:[.,\s]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
AMOUNT_PREFIX_RE = re.compile(rf"(S/\.?|US\$|USD|EUR|€|\$)\s?({_NUMBER})", re.IGNORECASE)
AMOUNT_SUFFIX_RE = re.compile(rf"\b({_NUMBER})\s+(nuevos soles|soles|d[oó]lares(?: americanos)?|euros)\b", re.IGNORECASE)
CURRENCIES = {"s/": "PEN", "s/.": "PEN", "us$": "USD", "usd": "USD", "$": "USD", "eur": "EUR", "€": "EUR",
              "soles": "PEN", "nuevos soles": "PEN", "dolares": "USD", "dólares": "USD",
              "dolares americanos": "USD", "dólares americanos": "USD", "euros": "EUR"}

CASE_RE = re.compile(
    r"\b(?:Expediente|Exp\.|Caso\s+Arbitral|Caso)\s*(?:N\s*[.°ºo]*\s*)?:?\s*([A-Z0-9]{1,10}(?:[-/][A-Z0-9]{1,10}){1,4})",
    re.IGNORECASE,
)
REFERENCE_RE = re.compile(
    r"\b(Resoluci[oó]n(?:\s+(?:Gerencial|Directoral|Ministerial|de\s+Secretar[ií]a\s+General))?|Oficio|Carta|"
    r"Memorando|Informe(?:\s+(?:T[eé]cnico|Legal|Pericial))?|Acta|Ley|Decreto\s+(?:Legislativo|Supremo|de\s+Urgencia))"
    r"\s+N\s*[.°ºo]*\s*(\d[\w]*(?:[-/][\w]+)*)",
    re.IGNORECASE,
)

LEGAL_SUFFIX_RE = re.compile(r"\b(S\.?A\.?C\.?|S\.?A\.?A\.?|S\.?R\.?L\.?|E\.?I\.?R\.?L\.?|S\.?A\.?)(?=\s|$|[,;)])")
_CAP = r"[A-ZÁÉÍÓÚÑ][\w&-]*"
_LINK = r"(?:de|del|la|las|los|y|e)"
ORG_COMPANY_RE = re.compile(
    rf"\b({_CAP}(?:[ \t]+(?:{_LINK}[ \t]+)?{_CAP}){{0,6}}[ \t]+(?:S\.A\.C\.|S\.A\.A\.|S\.R\.L\.|E\.I\.R\.L\.|S\.A\.))"
)
ORG_PUBLIC_RE = re.compile(
    rf"\b((?:Municipalidad|Ministerio|Consorcio|Universidad|Superintendencia|Gobierno\s+Regional)"
    rf"(?:[ \t]+(?:{_LINK}[ \t]+)?{_CAP}){{1,6}})"
)
ORG_PREFIX_RE = re.compile(
    r"^(?:(?:señores|señor|sres\.?|la\s+empresa|empresa|(?:la\s+)?oficina\s+de\s+recursos\s+humanos\s+de|"
    r"gerencia\s+general\s+de|representante\s+de)\s+)+",
    re.IGNORECASE,
)
ORG_KEYWORDS = ("municipalidad", "ministerio", "consorcio", "universidad", "gobierno regional", "superintendencia",
                "poder judicial", "centro de arbitraje", "centro de conciliación", "colegio de abogados", "banco")

# First words that mark a business name even without a legal suffix.
BUSINESS_WORDS = {
    "inversiones", "servicios", "constructora", "agroindustrias", "tecnologias", "transportes", "inmobiliaria",
    "distribuidora", "minera", "clinica", "empresa", "corporacion", "grupo", "comercial", "industrias",
    "consultora", "importadora", "exportadora", "negociaciones", "compania", "asociacion", "fundacion",
}

# Capitalized words that the generic NER model often takes for names in legal documents.
NOT_NAMES = {
    "convenio", "pretension", "materia", "declaro", "solicito", "considerando", "visto", "vistos", "resuelve",
    "primera", "segunda", "tercera", "cuarta", "quinta", "sexta", "clausula", "contrato", "arrendador",
    "arrendatario", "comitente", "locador", "vendedor", "comprador", "contratista", "entidad", "tribunal",
    "arbitraje", "conciliacion", "acta", "informe", "oficio", "memorando", "asunto", "referencia", "senor",
    "senora", "senores", "director", "presidente", "demandante", "demandada", "solicitante", "invitado",
    "atentamente", "expediente", "resolucion", "laudo", "hechos", "fundamentos", "anexos", "sumilla", "agenda",
    "acuerdos", "lima", "peru", "notifiquese", "registrese", "pagina", "articulo", "dni", "ruc",
}


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def _clean_span(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip(" ,.;:()\"'")


def parse_amount(raw: str) -> Decimal | None:
    """'1,234.56' / '1.234,56' / '1 234' -> Decimal. The last separator followed by 1-2 digits is decimal."""
    s = raw.replace(" ", "")
    last = max(s.rfind(","), s.rfind("."))
    if last != -1 and 1 <= len(s) - last - 1 <= 2:
        integer, decimals = s[:last], s[last + 1 :]
    else:
        integer, decimals = s, "0"
    integer = integer.replace(",", "").replace(".", "")
    try:
        return Decimal(f"{integer}.{decimals}")
    except InvalidOperation:
        return None


def _safe_date(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat() if 1900 <= year <= 2100 else None
    except ValueError:
        return None


def extract_regex(text: str, page: int) -> list[Entity]:
    found: list[Entity] = []
    add = lambda t, v, n: found.append(Entity(t, _clean_span(v), n, page))  # noqa: E731

    for m in EMAIL_RE.finditer(text):
        add(EntityType.EMAIL, m.group(0), m.group(0).lower())

    for m in DATE_TEXT_RE.finditer(text):
        iso = _safe_date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
        if iso:
            add(EntityType.DATE, m.group(0), iso)
    for m in DATE_NUM_RE.finditer(text):
        iso = _safe_date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        if iso:
            add(EntityType.DATE, m.group(0), iso)
    for m in DATE_ISO_RE.finditer(text):
        iso = _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if iso:
            add(EntityType.DATE, m.group(0), iso)

    for m in AMOUNT_PREFIX_RE.finditer(text):
        amount = parse_amount(m.group(2))
        if amount is not None and amount > 0:
            add(EntityType.AMOUNT, m.group(0), f"{CURRENCIES[m.group(1).lower()]} {amount:.2f}")
    for m in AMOUNT_SUFFIX_RE.finditer(text):
        amount = parse_amount(m.group(1))
        if amount is not None and amount > 0:
            add(EntityType.AMOUNT, m.group(0), f"{CURRENCIES[m.group(2).lower()]} {amount:.2f}")

    for m in CASE_RE.finditer(text):
        number = m.group(1).upper()
        if any(ch.isdigit() for ch in number):
            add(EntityType.CASE_NUMBER, m.group(0), number)

    for m in REFERENCE_RE.finditer(text):
        kind = _clean_span(m.group(1))
        add(EntityType.REFERENCE, m.group(0), f"{_fold(kind)} {m.group(2).upper()}")

    for pattern in (ORG_COMPANY_RE, ORG_PUBLIC_RE):
        for m in pattern.finditer(text):
            name = clean_org(m.group(1))
            if len(name.split()) >= 2:
                found.append(Entity(EntityType.ORGANIZATION, name, org_key(name), page))
    return found


def clean_org(name: str) -> str:
    return ORG_PREFIX_RE.sub("", re.sub(r"\s+", " ", name).strip()).strip(" ,;:")


def org_key(name: str) -> str:
    """Normalized organization name: folded, without dots, so 'S.A.C.' == 'SAC'."""
    return re.sub(r"\s+", " ", _fold(name).replace(".", "")).strip()


# --------------------------------------------------------------------- NER
_nlp_lock = threading.Lock()
_nlp = None
_nlp_failed = False


def get_nlp():  # noqa: ANN201
    """Load spaCy once per process; return None if the model is not installed."""
    global _nlp, _nlp_failed
    if _nlp is not None or _nlp_failed:
        return _nlp
    with _nlp_lock:
        if _nlp is None and not _nlp_failed:
            try:
                import spacy

                _nlp = spacy.load(SPACY_MODEL, disable=["parser", "lemmatizer"])
                logger.info("spaCy model %s loaded", SPACY_MODEL)
            except Exception:
                _nlp_failed = True
                logger.warning("spaCy model %s unavailable; person/organization extraction disabled", SPACY_MODEL)
    return _nlp


def _looks_like_org(span: str) -> bool:
    folded = _fold(span)
    first_word = folded.split()[0] if folded.split() else ""
    return (
        bool(LEGAL_SUFFIX_RE.search(span))
        or any(k in folded for k in ORG_KEYWORDS)
        or first_word in BUSINESS_WORDS
    )


def _valid_name(span: str) -> bool:
    tokens = span.split()
    if not 2 <= len(tokens) <= 5:
        return False
    for token in tokens:
        if token.lower() in {"de", "del", "la", "las", "los", "y"}:
            continue
        if not token[0].isupper() or token.isupper() or not token.replace("-", "").isalpha():
            return False
        if _fold(token) in NOT_NAMES:
            return False
    return True


def _valid_org(span: str) -> bool:
    if _looks_like_org(span):
        return True
    tokens = span.split()
    return 2 <= len(tokens) <= 8 and not span.isupper() and all(_fold(t) not in NOT_NAMES for t in tokens)


def extract_ner(text: str, page: int) -> list[Entity]:
    nlp = get_nlp()
    if nlp is None or not text.strip():
        return []
    found: list[Entity] = []
    for ent in nlp(text[:100_000]).ents:
        span = _clean_span(ent.text)
        if "\n" in ent.text or not span:
            continue
        if ent.label_ in ("PER", "ORG") and _looks_like_org(span):
            span = clean_org(span)
            found.append(Entity(EntityType.ORGANIZATION, span, org_key(span), page))
        elif ent.label_ == "PER" and _valid_name(span):
            found.append(Entity(EntityType.PERSON, span, _fold(span), page))
        elif ent.label_ == "ORG" and _valid_org(span):
            found.append(Entity(EntityType.ORGANIZATION, span, org_key(span), page))
    return found


def extract_entities(pages: list[tuple[int, str]]) -> list[tuple[Entity, int]]:
    """Run every extractor page by page; deduplicate by (type, normalized value).

    Returns each distinct entity with the page where it first appears and its number of occurrences.
    """
    first: dict[tuple[str, str], Entity] = {}
    counts: dict[tuple[str, str], int] = {}
    for page_number, text in pages:
        for entity in extract_regex(text, page_number) + extract_ner(text, page_number):
            key = (entity.entity_type, entity.normalized)
            first.setdefault(key, entity)
            counts[key] = counts.get(key, 0) + 1
    # NER often returns a company name without its legal suffix; keep only the fullest form.
    orgs = [k[1] for k in first if k[0] == EntityType.ORGANIZATION]

    def redundant(key: tuple[str, str]) -> bool:
        if key[0] not in (EntityType.ORGANIZATION, EntityType.PERSON):
            return False
        return any(other != key[1] and other.startswith(key[1] + " ") for other in orgs) or (
            key[0] == EntityType.PERSON and key[1] in orgs
        )

    return [(entity, counts[key]) for key, entity in first.items() if not redundant(key)]


def normalize_value(entity_type: str, value: str) -> str:
    """Normalize a value typed by a user the same way the extractors do."""
    if entity_type in (EntityType.DATE, EntityType.AMOUNT, EntityType.CASE_NUMBER, EntityType.REFERENCE, EntityType.EMAIL):
        for entity in extract_regex(value, 0):
            if entity.entity_type == entity_type:
                return entity.normalized
    if entity_type == EntityType.ORGANIZATION:
        return org_key(value)
    return _fold(_clean_span(value))
