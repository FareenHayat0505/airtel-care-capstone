import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
DATA = ROOT / "data"

urgency_order = {
    "urgent": 0,
    "normal": 1,
    "low": 2
}

risk_order = {
    "High": 0,
    "Medium": 1,
    "Low": 2
}


extractions = pd.read_csv(OUTPUTS / "extraction_results.csv")
tickets = pd.read_csv(DATA / "clean" / "tickets.csv")
scores = pd.read_csv(OUTPUTS / "churn_scores.csv")
features = pd.read_csv(OUTPUTS / "subscriber_features.csv")

accepted = extractions[extractions["status"] == "accepted"].copy()

queue_data = accepted.merge(
    tickets[["ticket_id", "subscriber_id", "created_at"]],
    on="ticket_id",
    how="inner",
    validate="one_to_one"
)

queue_data = queue_data.merge(
    scores,
    on="subscriber_id",
    how="left",
    validate="many_to_one"
)

queue_data = queue_data.merge(
    features[["subscriber_id", "churned"]],
    on="subscriber_id",
    how="left",
    validate="many_to_one"
)

if len(accepted) != 293 or len(queue_data) != 293:
    raise ValueError("Expected 293 accepted tickets with complete matches")

if queue_data[["risk_band", "churn_probability", "churned"]].isna().any().any():
    raise ValueError("Missing subscriber risk or churn information")

queue_data["urgency_rank"] = queue_data["urgency"].map(urgency_order)
queue_data["risk_rank"] = queue_data["risk_band"].map(risk_order)

if queue_data[["urgency_rank", "risk_rank"]].isna().any().any():
    raise ValueError("Unexpected urgency or risk-band value")

urgency_only = (
    queue_data.sort_values(
        ["urgency_rank", "created_at", "ticket_id"]
    )
    .drop_duplicates("subscriber_id")
    .head(25)
    .copy()
)

risk_aware = (
    queue_data.sort_values(
        ["urgency_rank", "risk_rank", "created_at", "ticket_id"]
    )
    .drop_duplicates("subscriber_id")
    .head(25)
    .copy()
)

priority_queue = risk_aware[
    [
        "ticket_id",
        "subscriber_id",
        "urgency",
        "issue_type",
        "risk_band",
        "churn_probability"
    ]
]

priority_queue.to_csv(
    OUTPUTS / "priority_queue.csv",
    index=False
)


def queue_churn_rate(queue):
    distinct_subscribers = queue.drop_duplicates("subscriber_id")
    return distinct_subscribers["churned"].mean()


base_churn_rate = features["churned"].mean()
urgency_churn_rate = queue_churn_rate(urgency_only)
risk_churn_rate = queue_churn_rate(risk_aware)

evaluation = {
    "base_churn_rate": round(float(base_churn_rate), 4),
    "urgency_only_distinct_subscribers": int(
        urgency_only["subscriber_id"].nunique()
    ),
    "urgency_only_churn_rate": round(float(urgency_churn_rate), 4),
    "risk_aware_distinct_subscribers": int(
        risk_aware["subscriber_id"].nunique()
    ),
    "risk_aware_churn_rate": round(float(risk_churn_rate), 4),
    "risk_aware_lift": round(
        float(risk_churn_rate / base_churn_rate), 4
    ),
    "urgency_only_low_band_tickets": int(
        (urgency_only["risk_band"] == "Low").sum()
    )
}

with open(OUTPUTS / "queue_evaluation.json", "w") as file:
    json.dump(evaluation, file, indent=4)

print("Accepted extractions:", len(accepted))
print("\nRisk-aware priority queue:")
print(priority_queue.to_string(index=False))
print("\nQueue evaluation:")
print(json.dumps(evaluation, indent=4))
