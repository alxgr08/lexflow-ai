"""Measure person/organization extraction against the synthetic corpus.

    python -m app.ml.evaluate_entities [--sample 400]

The generator builds every name from known lists, so the gold entities of each
document can be recovered exactly. Compares raw spaCy NER with the hybrid
extractor (spaCy + rules + regex) and writes artifacts/entity_metrics.json.
Regex-only types (dates, amounts, e-mails, case numbers) are covered by unit tests.
"""

import argparse
import csv
import importlib.util
import json
import random
import re
from datetime import UTC, datetime

from app.ml.classifier import ARTIFACTS_DIR
from app.ml.entities import EntityType, _fold, extract_entities, get_nlp, org_key
from app.ml.train import DEFAULT_DATA, REPO_DIR

OUTPUT = ARTIFACTS_DIR / "entity_metrics.json"


def load_generator():  # noqa: ANN201
    spec = importlib.util.spec_from_file_location("generate", REPO_DIR / "datasets" / "synthetic" / "generate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def gold_entities(text: str, gen) -> dict[str, set[str]]:  # noqa: ANN001
    names = re.compile(
        rf"\b(?:{'|'.join(gen.FIRST)}) (?:{'|'.join(gen.LAST)}) (?:{'|'.join(gen.LAST)})\b"
    )
    return {
        EntityType.PERSON: {_fold(m.group(0)) for m in names.finditer(text)},
        EntityType.ORGANIZATION: {org_key(c) for c in gen.COMPANIES if c in text},
    }


def raw_spacy(text: str) -> dict[str, set[str]]:
    doc = get_nlp()(text)
    return {
        EntityType.PERSON: {_fold(e.text.strip()) for e in doc.ents if e.label_ == "PER"},
        EntityType.ORGANIZATION: {org_key(e.text.strip()) for e in doc.ents if e.label_ == "ORG"},
    }


def hybrid(text: str) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {EntityType.PERSON: set(), EntityType.ORGANIZATION: set()}
    for entity, _ in extract_entities([(1, text)]):
        if entity.entity_type in result:
            result[entity.entity_type].add(entity.normalized)
    return result


def score(pairs: list[tuple[set[str], set[str]]]) -> dict:
    tp = sum(len(pred & gold) for pred, gold in pairs)
    fp = sum(len(pred - gold) for pred, gold in pairs)
    fn = sum(len(gold - pred) for pred, gold in pairs)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
            "true_positives": tp, "false_positives": fp, "false_negatives": fn}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sample", type=int, default=400)
    args = parser.parse_args()
    if get_nlp() is None:
        raise SystemExit("spaCy model not installed: python -m spacy download es_core_news_sm")

    gen = load_generator()
    with DEFAULT_DATA.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    random.Random(7).shuffle(rows)
    rows = rows[: args.sample]

    results: dict[str, dict] = {}
    for name, extractor in (("spacy_raw", raw_spacy), ("hybrid", hybrid)):
        per_type = {t: [] for t in (EntityType.PERSON, EntityType.ORGANIZATION)}
        for row in rows:
            gold, pred = gold_entities(row["text"], gen), extractor(row["text"])
            for t in per_type:
                per_type[t].append((pred[t], gold[t]))
        results[name] = {t: score(pairs) for t, pairs in per_type.items()}

    report = {
        "evaluated_at": datetime.now(UTC).isoformat(),
        "documents": len(rows),
        "spacy_model": "es_core_news_sm",
        "matching": "Coincidencia exacta del valor normalizado (minúsculas, sin tildes; organizaciones sin puntos).",
        "results": results,
        "limitations": [
            "Corpus sintético: los nombres vienen de listas fijas y tienen formato regular.",
            "Los nombres afectados por el ruido OCR simulado no cuentan como referencia y penalizan la precisión.",
        ],
    }
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for name, by_type in results.items():
        for t, s in by_type.items():
            print(f"{name:10} {t:13} P={s['precision']:.3f} R={s['recall']:.3f} F1={s['f1']:.3f}")
    print(f"Saved {OUTPUT}")


if __name__ == "__main__":
    main()
