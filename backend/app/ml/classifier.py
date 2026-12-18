"""Loads the trained classifier once per process and serves predictions."""

import json
import logging
import threading
from dataclasses import dataclass
from pathlib import Path

import joblib

logger = logging.getLogger(__name__)

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
MODEL_FILE = ARTIFACTS_DIR / "classifier.joblib"
METRICS_FILE = ARTIFACTS_DIR / "metrics.json"
MAX_CHARS = 20_000  # the opening pages carry the document type; keeps inference fast


@dataclass(frozen=True)
class Prediction:
    label: str
    confidence: float
    top: list[tuple[str, float]]
    model_version: str


class DocumentClassifier:
    def __init__(self, path: Path) -> None:
        # Only loads the local artifact produced by app.ml.train (joblib uses pickle).
        bundle = joblib.load(path)
        self.pipeline = bundle["pipeline"]
        self.version: str = bundle["version"]
        self.labels: list[str] = list(self.pipeline.classes_)

    def predict(self, text: str, top_k: int = 3) -> Prediction:
        proba = self.pipeline.predict_proba([text[:MAX_CHARS]])[0]
        ranked = sorted(zip(self.labels, proba, strict=True), key=lambda item: item[1], reverse=True)
        return Prediction(
            label=ranked[0][0],
            confidence=round(float(ranked[0][1]), 4),
            top=[(label, round(float(p), 4)) for label, p in ranked[:top_k]],
            model_version=self.version,
        )


_lock = threading.Lock()
_instance: DocumentClassifier | None = None
_load_failed = False


def get_classifier() -> DocumentClassifier | None:
    """Return the shared classifier, or None if the artifact is missing or invalid."""
    global _instance, _load_failed
    if _instance is not None or _load_failed:
        return _instance
    with _lock:
        if _instance is None and not _load_failed:
            try:
                _instance = DocumentClassifier(MODEL_FILE)
                logger.info("Classifier %s loaded", _instance.version)
            except Exception:
                _load_failed = True
                logger.exception("Could not load classifier from %s; run `python -m app.ml.train`", MODEL_FILE)
    return _instance


def load_metrics() -> dict | None:
    if not METRICS_FILE.is_file():
        return None
    return json.loads(METRICS_FILE.read_text(encoding="utf-8"))
