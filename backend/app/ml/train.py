"""Train and evaluate the document classifier (TF-IDF + Logistic Regression).

    python -m app.ml.train [--data ../datasets/synthetic/documents.csv]

Evaluation protocol (all numbers are written to artifacts/metrics.json):
1. Unseen-template holdout (primary): one whole template per category is kept out of
   training, so the test documents have layouts the model never saw.
2. Random stratified 80/20 split (secondary): in-distribution performance.
The regularization strength alpha (= 1/C) is chosen by GroupKFold cross-validation on the training part only.
Finally the model is refit on the full dataset and saved for the API.
"""

import argparse
import csv
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, log_loss, precision_recall_fscore_support
from sklearn.model_selection import GridSearchCV, GroupKFold, train_test_split
from sklearn.pipeline import Pipeline

from app.ml.classifier import ARTIFACTS_DIR, MODEL_FILE, METRICS_FILE
from app.ml.preprocessing import SPANISH_STOPWORDS, normalize_text

REPO_DIR = Path(__file__).resolve().parents[3]
DEFAULT_DATA = REPO_DIR / "datasets" / "synthetic" / "documents.csv"
SEED = 42
THRESHOLDS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8]


def build_pipeline(alpha: float = 1.0) -> Pipeline:
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    preprocessor=normalize_text,
                    stop_words=sorted(SPANISH_STOPWORDS),
                    ngram_range=(1, 2),
                    min_df=2,
                    max_df=0.9,
                    sublinear_tf=True,
                    max_features=30_000,
                ),
            ),
            ("clf", LogisticRegression(alpha=alpha, max_iter=3000, class_weight="balanced")),
        ]
    )


def load_dataset(path: Path) -> tuple[list[str], np.ndarray, np.ndarray]:
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    texts = [r["text"] for r in rows]
    return texts, np.array([r["label"] for r in rows]), np.array([r["template"] for r in rows])




ALPHAS = [0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1.0]


def summarize(y_true: np.ndarray, proba: np.ndarray, classes: list[str], labels: list[str]) -> dict:
    """Metrics from predicted probabilities (columns ordered as `classes`)."""
    y_pred = np.array([classes[i] for i in proba.argmax(axis=1)])
    confidence = proba.max(axis=1)
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average=None, zero_division=0
    )
    macro = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
    correct = y_pred == y_true
    return {
        "samples": len(y_true),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_precision": round(float(macro[0]), 4),
        "macro_recall": round(float(macro[1]), 4),
        "macro_f1": round(float(macro[2]), 4),
        "log_loss": round(float(log_loss(y_true, proba, labels=classes)), 4),
        "per_class": [
            {
                "label": label,
                "precision": round(float(p), 4),
                "recall": round(float(r), 4),
                "f1": round(float(f), 4),
                "support": int(s),
            }
            for label, p, r, f, s in zip(labels, precision, recall, f1, support, strict=True)
        ],
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        "threshold_analysis": [
            {
                "threshold": t,
                "coverage": round(float((confidence >= t).mean()), 4),
                "accuracy_above": round(float(correct[confidence >= t].mean()), 4) if (confidence >= t).any() else None,
                "accuracy_below": round(float(correct[confidence < t].mean()), 4) if (confidence < t).any() else None,
            }
            for t in THRESHOLDS
        ],
        "mean_confidence_correct": round(float(confidence[correct].mean()), 4) if correct.any() else None,
        "mean_confidence_wrong": round(float(confidence[~correct].mean()), 4) if (~correct).any() else None,
    }


def select_alpha(texts: list[str], y: np.ndarray, groups: np.ndarray) -> float:
    """Pick the regularization that gives the best-calibrated probabilities on unseen templates."""
    search = GridSearchCV(
        build_pipeline(),
        {"clf__alpha": ALPHAS},
        cv=GroupKFold(n_splits=3),
        scoring="neg_log_loss",
        n_jobs=-1,
    )
    search.fit(texts, y, groups=groups)
    return float(search.best_params_["clf__alpha"])


def template_index(groups: np.ndarray) -> np.ndarray:
    return np.array([int(g.rsplit(":", 1)[1]) for g in groups])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()

    texts, y, groups = load_dataset(args.data)
    labels = sorted(set(y))
    data_hash = hashlib.sha256(args.data.read_bytes()).hexdigest()[:8]
    fold_of = template_index(groups)

    # 1) Leave-one-template-out CV with nested alpha selection.
    oof = np.zeros((len(texts), len(labels)))
    folds = []
    for k in sorted(set(fold_of)):
        train_idx, test_idx = np.where(fold_of != k)[0], np.where(fold_of == k)[0]
        train_texts = [texts[i] for i in train_idx]
        alpha = select_alpha(train_texts, y[train_idx], groups[train_idx])
        model = build_pipeline(alpha).fit(train_texts, y[train_idx])
        assert list(model.classes_) == labels
        oof[test_idx] = model.predict_proba([texts[i] for i in test_idx])
        fold_acc = accuracy_score(y[test_idx], np.array(labels)[oof[test_idx].argmax(axis=1)])
        folds.append({"fold": int(k), "alpha": alpha, "accuracy": round(float(fold_acc), 4)})
        print(f"  fold {k}: alpha={alpha} accuracy={fold_acc:.4f}")
    unseen = summarize(y, oof, labels, labels)
    fold_accs = np.array([f["accuracy"] for f in folds])

    # 2) Final hyper-parameter on all data (template-grouped), then refit.
    best_alpha = select_alpha(texts, y, groups)

    # 3) Random stratified split (in-distribution), for comparison.
    tr, te = train_test_split(np.arange(len(texts)), test_size=0.2, stratify=y, random_state=SEED)
    model_random = build_pipeline(best_alpha).fit([texts[i] for i in tr], y[tr])
    random_split = summarize(y[te], model_random.predict_proba([texts[i] for i in te]), labels, labels)

    final = build_pipeline(best_alpha).fit(texts, y)
    trained_at = datetime.now(UTC)
    version = f"tfidf-logreg-{trained_at:%Y%m%d}-{data_hash}"

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": final, "version": version, "labels": labels}, MODEL_FILE, compress=3)

    metrics = {
        "model_version": version,
        "trained_at": trained_at.isoformat(),
        "algorithm": "TF-IDF (1-2 gramas, sublinear tf) + Logistic Regression multinomial (class_weight=balanced)",
        "hyperparameters": {
            "alpha": best_alpha,
            "alpha_grid": ALPHAS,
            "selection": "GridSearchCV con GroupKFold(3) por plantilla, métrica log-loss",
        },
        "dataset": {
            "path": args.data.relative_to(REPO_DIR).as_posix() if args.data.is_relative_to(REPO_DIR) else str(args.data),
            "sha256_prefix": data_hash,
            "documents": len(texts),
            "templates": len(set(groups)),
            "synthetic": True,
            "class_counts": {label: int((y == label).sum()) for label in labels},
            "vocabulary_size": len(final.named_steps["tfidf"].vocabulary_),
        },
        "labels": labels,
        "evaluations": {
            "unseen_templates": {
                "description": (
                    "Validación cruzada dejando fuera una plantilla por categoría en cada pliegue (4 pliegues). "
                    "Cada documento se predice con un modelo que nunca vio su plantilla."
                ),
                "folds": folds,
                "fold_accuracy_mean": round(float(fold_accs.mean()), 4),
                "fold_accuracy_std": round(float(fold_accs.std()), 4),
                **unseen,
            },
            "random_split": {
                "description": "División aleatoria estratificada 80/20 (mismas plantillas en entrenamiento y prueba).",
                "train_samples": len(tr),
                **random_split,
            },
        },
        "limitations": [
            "Dataset sintético generado por plantillas: las métricas sobreestiman el rendimiento con documentos reales.",
            "La división aleatoria llega a ~100 % porque comparte plantillas con el entrenamiento; no es una cifra representativa.",
            "No es un clasificador validado para producción; requiere documentos reales etiquetados para validarse.",
            "Solo considera el texto; documentos escaneados sin OCR no pueden clasificarse.",
        ],
    }
    METRICS_FILE.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Model {version}  (alpha={best_alpha})")
    print(
        f"  unseen templates: accuracy={unseen['accuracy']}  macro_f1={unseen['macro_f1']}  "
        f"folds={fold_accs.mean():.3f}±{fold_accs.std():.3f}"
    )
    print(f"  random split:     accuracy={random_split['accuracy']}  macro_f1={random_split['macro_f1']}")
    print(f"Saved {MODEL_FILE.name} and {METRICS_FILE.name} in {ARTIFACTS_DIR}")


if __name__ == "__main__":
    main()
