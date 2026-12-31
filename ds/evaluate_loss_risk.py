"""Compare loss-risk classifiers on the existing undated Sample Superstore CSV."""

import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import numpy as np
import sklearn
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


SOURCE = Path(__file__).resolve().parents[1] / "SampleSuperstore.csv"
CATEGORICAL = ("Region", "Category", "Sub-Category", "Segment")
NUMERIC = ("Quantity", "Discount")
FEATURES = (*CATEGORICAL, *NUMERIC)
SEED = 42


def load_data():
    with SOURCE.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames
        rows = list(reader)
    if any(not row[field].strip() for row in rows for field in (*FEATURES, "Profit")):
        raise ValueError("A selected feature or target value is missing.")
    categories = [tuple(row[name] for name in CATEGORICAL) for row in rows]
    numbers = [(int(row["Quantity"]), Decimal(row["Discount"])) for row in rows]
    combos = [(*category, *number) for category, number in zip(categories, numbers, strict=True)]
    group_ids = {combo: idx for idx, combo in enumerate(dict.fromkeys(combos))}
    groups = np.array([group_ids[combo] for combo in combos])
    features = np.array([(*category, quantity, float(discount))
                         for category, (quantity, discount) in zip(categories, numbers, strict=True)],
                        dtype=object)
    target = np.array([Decimal(row["Profit"]) < 0 for row in rows], dtype=int)
    return fields, features, target, groups


def pipelines():
    categorical = list(range(len(CATEGORICAL)))
    numeric = list(range(len(CATEGORICAL), len(FEATURES)))
    logistic_prep = ColumnTransformer([
        ("category", OneHotEncoder(handle_unknown="ignore"), categorical),
        ("numeric", StandardScaler(), numeric),
    ])
    forest_prep = ColumnTransformer([
        ("category", OneHotEncoder(handle_unknown="ignore"), categorical),
        ("numeric", "passthrough", numeric),
    ])
    return {
        "prevalence_baseline": DummyClassifier(strategy="prior"),
        "logistic_regression": make_pipeline(
            logistic_prep, LogisticRegression(max_iter=500, random_state=SEED)
        ),
        "random_forest": make_pipeline(
            forest_prep,
            RandomForestClassifier(n_estimators=250, min_samples_leaf=8, random_state=SEED),
        ),
    }


def evaluate(target, scores):
    flagged = scores >= 0.5
    tn, fp, fn, tp = confusion_matrix(target, flagged, labels=[0, 1]).ravel()
    return {
        "average_precision": float(average_precision_score(target, scores)),
        "roc_auc": float(roc_auc_score(target, scores)),
        "precision_at_cutoff": float(precision_score(target, flagged, zero_division=0)),
        "recall_at_cutoff": float(recall_score(target, flagged)),
        "flagged_rows": int(flagged.sum()),
        "true_negatives": int(tn),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_positives": int(tp),
    }


def checked_splits(cv, features, target, groups):
    for train, validation in cv.split(features, target, groups):
        if np.intersect1d(groups[train], groups[validation]).size:
            raise ValueError("A predictor combination crossed a split boundary.")
        yield train, validation


def main():
    fields, features, target, groups = load_data()
    outer = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    train, test = next(checked_splits(outer, features, target, groups))
    train_x, train_y, train_groups = features[train], target[train], groups[train]
    test_x, test_y = features[test], target[test]
    inner = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED + 1)
    cv_splits = list(checked_splits(inner, train_x, train_y, train_groups))
    models = pipelines()
    discount_index = FEATURES.index("Discount")

    def rule_score(row_features):
        return (row_features[:, discount_index].astype(float) >= 0.30).astype(int)

    cv = {
        "discount_30_percent_rule": [
            float(average_precision_score(train_y[validation], rule_score(train_x[validation])))
            for _, validation in cv_splits
        ]
    }
    for name, model in models.items():
        scores = []
        for fit, validation in cv_splits:
            fitted = clone(model).fit(train_x[fit], train_y[fit])
            predictions = fitted.predict_proba(train_x[validation])[:, 1]
            scores.append(float(average_precision_score(train_y[validation], predictions)))
        cv[name] = scores

    best = max(("logistic_regression", "random_forest"), key=lambda name: np.mean(cv[name]))
    holdout = {"discount_30_percent_rule": evaluate(test_y, rule_score(test_x))}
    for name, model in models.items():
        fitted = clone(model).fit(train_x, train_y)
        holdout[name] = evaluate(test_y, fitted.predict_proba(test_x)[:, 1])

    output = {
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "source_fields": fields,
        "features": FEATURES,
        "target": "Profit < 0",
        "rows": len(target),
        "loss_rows": int(target.sum()),
        "train_rows": len(train),
        "train_loss_rows": int(train_y.sum()),
        "train_feature_combinations": int(np.unique(train_groups).size),
        "holdout_rows": len(test),
        "holdout_loss_rows": int(test_y.sum()),
        "holdout_feature_combinations": int(np.unique(groups[test]).size),
        "group_overlap": 0,
        "model_probability_cutoff": 0.5,
        "seed": SEED,
        "numpy_version": np.__version__,
        "scikit_learn_version": sklearn.__version__,
        "selected_model_by_training_cv_average_precision": best,
        "training_cv_average_precision": {
            name: {"mean": float(np.mean(scores)), "std": float(np.std(scores)), "folds": scores}
            for name, scores in cv.items()
        },
        "holdout_metrics": holdout,
    }
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
