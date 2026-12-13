import argparse
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.pipeline import make_pipeline, make_union

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TARGETS = ["category", "issue_type", "priority"]
VERIFIED_WEIGHT = 10  


def build_model():
    features = make_union(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True),
    )
    return make_pipeline(features, LogisticRegression(C=8, max_iter=2000, class_weight="balanced"))


def main(include_db=False, extra_csv=None):
    data = pd.read_csv(ROOT / "data" / "incidents_train.csv")
    real = 0
    if extra_csv:
        data = pd.concat([data, pd.read_csv(extra_csv)[["text", *TARGETS]]], ignore_index=True)
    if include_db:
        from core import db
        db.init_db()
        rows = db.verified_examples()
        real = len(rows)
        if rows:
            data = pd.concat([data, pd.DataFrame(rows * VERIFIED_WEIGHT)], ignore_index=True)
    data = data.dropna(subset=["text", *TARGETS])
    holdout = pd.read_csv(ROOT / "data" / "holdout.csv")

    models = {}
    metrics = {"training_rows": len(data), "verified_db_incidents": real, "holdout_rows": len(holdout)}
    for target in TARGETS:
        models[target] = build_model().fit(data["text"], data[target])
        if target in holdout:
            pred = models[target].predict(holdout["text"])
            metrics[target] = {
                "holdout_accuracy": round(accuracy_score(holdout[target], pred), 3),
                "holdout_macro_f1": round(f1_score(holdout[target], pred, average="macro"), 3),
            }
            print(f"\n== {target} ==\n{classification_report(holdout[target], pred, zero_division=0)}")

    (ROOT / "models").mkdir(exist_ok=True)
    tmp = ROOT / "models" / "classifier.tmp"
    joblib.dump(models, tmp)
    tmp.replace(ROOT / "models" / "classifier.joblib")  # atomic swap while the app is running
    (ROOT / "models" / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--include-db", action="store_true")
    parser.add_argument("--extra-csv", help="your own labelled tickets: text,category,issue_type,priority")
    args = parser.parse_args()
    main(args.include_db, args.extra_csv)
