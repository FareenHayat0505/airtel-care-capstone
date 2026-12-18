import os
import json
import pandas as pd
import numpy as np

from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from imblearn.pipeline import Pipeline as ImbPipeline
from sklearn.metrics import confusion_matrix

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
import time

from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from imblearn.over_sampling import SMOTE
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.model_selection import cross_val_predict

os.makedirs("outputs", exist_ok=True)

df = pd.read_csv("outputs/subscriber_features.csv")

df["tickets_90d"] = df["tickets_90d"].fillna(0)
df["high_priority_tickets"] = df["high_priority_tickets"].fillna(0)

numeric_candidates = [
    "tenure_months",
    "monthly_charges_inr",
    "support_calls_30d",
    "autopay",
    "tickets_90d",
    "avg_resolution_hours",
    "high_priority_tickets",
    "usage_change_pct",
    "usage_3m_avg_gb"
]

categorical_candidates = ["line", "contract"]

candidates = numeric_candidates + categorical_candidates

X = pd.get_dummies(
    df[candidates],
    columns=categorical_candidates,
    drop_first=True
).astype(float)

y = df["churned"]

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

lazy_predictions = [0] * len(y_test)

results = {
    "train_rows": int(len(X_train)),
    "test_rows": int(len(X_test)),
    "train_churners": int(y_train.sum()),
    "test_churners": int(y_test.sum()),
    "lazy_accuracy": float((y_test == 0).mean()),
    "lazy_recall": 0.0
}

with open("outputs/split_and_baseline.json", "w") as file:
    json.dump(results, file, indent=4)

print(json.dumps(results, indent=4))

leakage_df = df[numeric_candidates].copy()

leakage_df["retention_offer_declined"] = df[
    "retention_offer_declined"
]

leakage_df["cancellation_reason"] = (
    df["cancellation_reason"].notna().astype(int)
)

leakage_df["avg_resolution_hours"] = leakage_df[
    "avg_resolution_hours"
].fillna(leakage_df["avg_resolution_hours"].median())

leakage_results = []

for feature in leakage_df.columns:
    auc = roc_auc_score(y, leakage_df[feature])

    direction_free_auc = max(auc, 1 - auc)

    leakage_results.append({
        "feature": feature,
        "single_feature_auc": direction_free_auc,
        "flagged": direction_free_auc >= 0.90
    })

leakage_results_df = pd.DataFrame(leakage_results)

leakage_results_df.to_csv(
    "outputs/leakage_scan.csv",
    index=False
)

print(leakage_results_df.to_string(index=False))

leakage_features = leakage_df[
    ["retention_offer_declined", "cancellation_reason"]
]

X_leaky = pd.concat(
    [X, leakage_features],
    axis=1
)

model_results = []

for variant, features in [
    ("clean", X),
    ("with_leakage", X_leaky)
]:
    model = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("model", LogisticRegression(random_state=42, max_iter=1000))
    ])

    model.fit(features.loc[X_train.index], y_train)

    probabilities = model.predict_proba(
        features.loc[X_test.index]
    )[:, 1]

    coefficients = np.abs(
        model.named_steps["model"].coef_[0]
    )

    largest_coefficient = coefficients.max()

    other_coefficients = coefficients[
        coefficients != largest_coefficient
    ]

    model_results.append({
        "variant": variant,
        "test_auc": roc_auc_score(y_test, probabilities),
        "largest_abs_coefficient": largest_coefficient,
        "median_abs_other_coefficients": np.median(other_coefficients)
    })

comparison_df = pd.DataFrame(model_results)

comparison_df.to_csv(
    "outputs/leakage_model_comparison.csv",
    index=False
)

print(comparison_df.to_string(index=False))
models = [
    ("lr", LogisticRegression(random_state=42, max_iter=1000)),
    ("knn_k3", KNeighborsClassifier(n_neighbors=3)),
    ("knn_k5", KNeighborsClassifier(n_neighbors=5)),
    ("knn_k7", KNeighborsClassifier(n_neighbors=7)),
    ("knn_k9", KNeighborsClassifier(n_neighbors=9)),
    ("knn_k11", KNeighborsClassifier(n_neighbors=11)),
    ("knn_k7_manhattan", KNeighborsClassifier(n_neighbors=7, p=1)),
    ("dt_entropy", DecisionTreeClassifier(criterion="entropy", random_state=42)),
    ("dt_gini", DecisionTreeClassifier(criterion="gini", random_state=42)),
    ("dt_entropy_d4", DecisionTreeClassifier(criterion="entropy", max_depth=4, random_state=42)),
    ("rf_10", RandomForestClassifier(n_estimators=10, random_state=42)),
    ("rf_20", RandomForestClassifier(n_estimators=20, random_state=42)),
    ("rf_50", RandomForestClassifier(n_estimators=50, random_state=42)),
    ("rf_100", RandomForestClassifier(n_estimators=100, random_state=42)),
    ("gb_lr0.1", GradientBoostingClassifier(learning_rate=0.1, max_depth=3, n_estimators=100, random_state=42)),
    ("gb_lr0.5", GradientBoostingClassifier(learning_rate=0.5, max_depth=3, n_estimators=100, random_state=42))
]

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

scoring = ["f1", "roc_auc", "accuracy"]

comparison_results = []

for name, classifier in models:
    pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        ("model", classifier)
    ])

    start_time = time.perf_counter()

    scores = cross_validate(
        pipeline,
        X_train,
        y_train,
        cv=cv,
        scoring=scoring,
        return_train_score=True,
        n_jobs=-1
    )

    fit_seconds = time.perf_counter() - start_time

    comparison_results.append({
        "model": name,
        "cv_f1_mean": scores["test_f1"].mean(),
        "cv_f1_std": scores["test_f1"].std(ddof=1),
        "cv_auc_mean": scores["test_roc_auc"].mean(),
        "cv_auc_std": scores["test_roc_auc"].std(ddof=1),
        "cv_auc_low": scores["test_roc_auc"].mean() - 2 * scores["test_roc_auc"].std(ddof=1),
        "cv_auc_high": scores["test_roc_auc"].mean() + 2 * scores["test_roc_auc"].std(ddof=1),
        "cv_accuracy_mean": scores["test_accuracy"].mean(),
        "train_accuracy_mean": scores["train_accuracy"].mean(),
        "fit_seconds_mean": fit_seconds / 5
    })

model_comparison_df = pd.DataFrame(comparison_results)

model_comparison_df.to_csv(
    "outputs/model_comparison.csv",
    index=False
)

print(model_comparison_df.sort_values(
    "cv_auc_mean",
    ascending=False
).to_string(index=False))
imbalance_strategies = [
    ("none", None, None),
    ("class_weight", None, "balanced"),
    ("smote", SMOTE(random_state=42), None)
]

imbalance_results = []

for strategy, sampler, class_weight in imbalance_strategies:

    pipeline_steps = [
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler())
    ]

    if sampler is not None:
        pipeline_steps.append(("sampler", sampler))

    pipeline_steps.append((
        "model",
        LogisticRegression(
            random_state=42,
            max_iter=1000,
            class_weight=class_weight
        )
    ))

    if sampler is None:
        pipeline = Pipeline(pipeline_steps)
    else:

        pipeline = ImbPipeline(pipeline_steps)

    pipeline.fit(X_train, y_train)

    predictions = pipeline.predict(X_test)
    probabilities = pipeline.predict_proba(X_test)[:, 1]

    imbalance_results.append({
        "strategy": strategy,
        "accuracy": accuracy_score(y_test, predictions),
        "precision": precision_score(y_test, predictions, zero_division=0),
        "recall": recall_score(y_test, predictions, zero_division=0),
        "f1": f1_score(y_test, predictions, zero_division=0),
        "roc_auc": roc_auc_score(y_test, probabilities)
    })

smote_train_rows = len(
    SMOTE(random_state=42).fit_resample(
        SimpleImputer(strategy="median").fit_transform(X_train),
        y_train
    )[0]
)

smote_train_churners = int(
    SMOTE(random_state=42).fit_resample(
        SimpleImputer(strategy="median").fit_transform(X_train),
        y_train
    )[1].sum()
)

imbalance_df = pd.DataFrame(imbalance_results)

imbalance_df.to_csv(
    "outputs/imbalance_comparison.csv",
    index=False
)

print(imbalance_df.to_string(index=False))

results["smote_train_rows"] = int(smote_train_rows)
results["smote_train_churners"] = int(smote_train_churners)

with open("outputs/split_and_baseline.json", "w") as file:
    json.dump(results, file, indent=4)




weighted_lr = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("model", LogisticRegression(
        random_state=42,
        max_iter=1000,
        class_weight="balanced"
    ))
])

weighted_lr.fit(X_train, y_train)

test_probabilities = weighted_lr.predict_proba(X_test)[:, 1]


threshold_results = []

for threshold in np.arange(0.10, 1.001, 0.05):
    predictions = (test_probabilities >= threshold).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y_test,
        predictions,
        labels=[0, 1]
    ).ravel()

    precision = precision_score(
        y_test, predictions, zero_division=0
    )

    recall = recall_score(
        y_test, predictions, zero_division=0
    )

    f1 = f1_score(
        y_test, predictions, zero_division=0
    )

    net_value = tp * 0.35 * 4800 - (tp + fp) * 500

    threshold_results.append({
        "threshold": round(float(threshold), 2),
        "tp": int(tp),
        "fp": int(fp),
        "fn": int(fn),
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "net_value_inr": net_value
    })

threshold_df = pd.DataFrame(threshold_results)

threshold_df.to_csv(
    "outputs/threshold_table.csv",
    index=False
)

net_best = threshold_df.loc[
    threshold_df["net_value_inr"].idxmax()
]

f1_best = threshold_df.loc[
    threshold_df["f1"].idxmax()
]

chosen_threshold = {
    "threshold": float(net_best["threshold"]),
    "net_value_inr": float(net_best["net_value_inr"]),
    "f1_optimal_threshold": float(f1_best["threshold"]),
    "net_value_at_f1_optimal_inr": float(f1_best["net_value_inr"])
}

with open("outputs/chosen_threshold.json", "w") as file:
    json.dump(chosen_threshold, file, indent=4)

print(threshold_df.to_string(index=False))
print(json.dumps(chosen_threshold, indent=4))
plain_lr = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
    ("model", LogisticRegression(
        random_state=42,
        max_iter=1000
    ))
])

plain_lr.fit(X_train, y_train)

lr_coefficients = plain_lr.named_steps["model"].coef_[0]

coefficient_df = pd.DataFrame({
    "feature": X.columns,
    "coefficient": lr_coefficients
})

coefficient_df.to_csv(
    "outputs/lr_coefficients.csv",
    index=False
)

cv_predictions = cross_val_predict(
    weighted_lr,
    X,
    y,
    cv=StratifiedKFold(5, shuffle=True, random_state=42),
    method="predict_proba"
)[:, 1]

oof_auc = roc_auc_score(y, cv_predictions)

chosen_threshold_value = chosen_threshold["threshold"]

risk_bands = np.where(
    cv_predictions >= chosen_threshold_value,
    "High",
    np.where(
        cv_predictions >= chosen_threshold_value / 2,
        "Medium",
        "Low"
    )
)

churn_scores = pd.DataFrame({
    "subscriber_id": df["subscriber_id"],
    "churn_probability": np.round(cv_predictions, 4),
    "risk_band": risk_bands
})

churn_scores.to_csv(
    "outputs/churn_scores.csv",
    index=False
)

risk_summary = churn_scores.groupby("risk_band").agg(
    subscribers=("subscriber_id", "count"),
    churn_rate=("subscriber_id", lambda ids: y.loc[ids.index].mean())
).reindex(["High", "Medium", "Low"])

churn_scores_summary = {
    "oof_roc_auc": float(oof_auc),
    "threshold": float(chosen_threshold_value),
    "rows_per_band": risk_summary["subscribers"].astype(int).to_dict(),
    "churn_rate_per_band": risk_summary["churn_rate"].round(4).to_dict()
}

with open("outputs/churn_scores_summary.json", "w") as file:
    json.dump(churn_scores_summary, file, indent=4)

print(coefficient_df.to_string(index=False))
print(json.dumps(churn_scores_summary, indent=4))
