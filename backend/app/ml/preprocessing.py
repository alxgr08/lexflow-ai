"""Text normalization shared by training and inference.

The trained pipeline stores a reference to `normalize_text`, so this module path
must stay stable (changing it requires retraining the model).
"""

import re
import unicodedata

_NON_LETTERS = re.compile(r"[^a-zñ\s]")
_SPACES = re.compile(r"\s+")

# Spanish function words, written without accents (text is accent-folded first).
SPANISH_STOPWORDS = frozenset(
    """
    a al algo algun alguna algunas alguno algunos ante antes aquel aquella aquellas aquellos aqui asi aun
    cada como con contra cual cuales cuando de del desde donde dos e el ella ellas ello ellos en entre era
    eran es esa esas ese eso esos esta estaba estado estan estar estas este esto estos fue fueron ha han
    hasta hay la las le les lo los mas me mi mis mucho muy nada ni no nos nosotros o os otra otras otro
    otros para pero poco por porque que quien quienes se sea sean segun ser si sido siendo sin sobre su
    sus tal tambien tanto te tiene tienen todo todos tu tus un una unas uno unos usted ustedes y ya yo
    dicho dicha mismo misma cuyo cuya n
    """.split()
)


def fold_accents(text: str) -> str:
    """Remove diacritics but keep ñ, which changes meaning in Spanish."""
    text = text.replace("ñ", "\0").replace("Ñ", "\0")
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.replace("\0", "ñ")


def normalize_text(text: str) -> str:
    """Lowercase, fold accents, drop digits/punctuation and collapse whitespace."""
    text = fold_accents(text.lower())
    text = _NON_LETTERS.sub(" ", text)
    return _SPACES.sub(" ", text).strip()
