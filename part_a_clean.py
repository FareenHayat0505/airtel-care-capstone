import pandas as pd
import json
import re
import os

df = pd.read_csv(
    "data/raw_subscribers.csv",
    dtype=str,
    keep_default_na=False
)

print(df.shape)
print(df.head())
def is_missing(value):
    return str(value).strip().lower() in ["", "na", "null", "none"]
audit = []

audit.append({
    "check": "rows",
    "value": len(df)
})



exact_duplicates = df.duplicated().sum()

audit.append({
    "check": "exact_duplicate_rows",
    "value": exact_duplicates
})


df_no_exact = df.drop_duplicates()

key_duplicates = df_no_exact["subscriber_id"].duplicated().sum()

audit.append({
    "check": "key_duplicate_rows_after_exact",
    "value": key_duplicates
})


missing_tenure = df["tenure_months"].apply(is_missing).sum()

audit.append({
    "check": "missing_tenure_months",
    "value": missing_tenure
})


missing_charges = df["monthly_charges_inr"].apply(is_missing).sum()

audit.append({
    "check": "missing_monthly_charges_inr",
    "value": missing_charges
})


missing_calls = df["support_calls_30d"].apply(is_missing).sum()

audit.append({
    "check": "missing_support_calls_30d",
    "value": missing_calls
})


missing_plan = df["plan_id"].apply(is_missing).sum()

audit.append({
    "check": "missing_plan_id",
    "value": missing_plan
})


contract_distinct = df["contract"].nunique()

audit.append({
    "check": "contract_distinct_raw",
    "value": contract_distinct
})


city_distinct = df["city"].nunique()

audit.append({
    "check": "city_distinct_raw",
    "value": city_distinct
})


tenure_numeric = pd.to_numeric(df["tenure_months"], errors="coerce")

tenure_out = (
    (tenure_numeric < 1) | (tenure_numeric > 72)
).sum()

audit.append({
    "check": "tenure_out_of_range",
    "value": tenure_out
})


charges_numeric = pd.to_numeric(
    df["monthly_charges_inr"],
    errors="coerce"
)

charges_not_positive = (charges_numeric <= 0).sum()

audit.append({
    "check": "monthly_charges_not_positive",
    "value": charges_not_positive
})

print(audit)
total_numeric = pd.to_numeric(
    df["total_billed_inr"],
    errors="coerce"
)

valid_billing = (
    tenure_numeric.between(1, 72) &
    (charges_numeric > 0) &
    total_numeric.notna()
)

billing_mismatch = (
    total_numeric[valid_billing] !=
    (tenure_numeric[valid_billing] * charges_numeric[valid_billing])
).sum()

audit.append({
    "check": "billing_total_mismatch",
    "value": billing_mismatch
})


signup_dates = pd.to_datetime(
    df["signup_date"],
    errors="coerce"
)

unparseable_dates = signup_dates.isna().sum()

audit.append({
    "check": "unparseable_signup_date",
    "value": unparseable_dates
})
plans = pd.read_csv(
    "data/plans.csv",
    dtype=str,
    keep_default_na=False
)

valid_plan_ids = set(plans["plan_id"])

unknown_plan = (
    ~df["plan_id"].apply(is_missing) &
    ~df["plan_id"].isin(valid_plan_ids)
).sum()

audit.append({
    "check": "unknown_plan_id",
    "value": unknown_plan
})


audit_df = pd.DataFrame(audit)

audit_df.to_csv(
    "outputs/audit_report.csv",
    index=False
)

print(audit_df)
def clean_subscribers():
    clean_df = df.copy()
    for col in clean_df.columns:
        clean_df[col] = clean_df[col].apply(
            lambda x: re.sub(r"\s+", " ", x).strip()
        )
    for col in clean_df.columns:
        if col != "cancellation_reason":
            clean_df[col] = clean_df[col].apply(
                lambda x: pd.NA if is_missing(x) else x
            )
    clean_df["name"] = clean_df["name"].apply(
        lambda x: x.title() if pd.notna(x) else x
    )
    clean_df["phone"] = clean_df["phone"].apply(
        lambda x: re.sub(r"\D", "", x)[-10:] if pd.notna(x) else x
    )
    clean_df["contract"] = clean_df["contract"].apply(
        lambda x: x.lower().replace(" ", "-") if pd.notna(x) else x
    )

    clean_df["contract"] = clean_df["contract"].replace({
        "mnth-to-month": "month-to-month"
    })
    clean_df["city"] = clean_df["city"].apply(
        lambda x: x.title() if pd.notna(x) else x
    )
    exact_duplicates_dropped = clean_df.duplicated().sum()

    clean_df = clean_df.drop_duplicates(keep="first").copy()

    print("Exact duplicates removed:", exact_duplicates_dropped)
    clean_df["_row_order"] = range(len(clean_df))

    clean_df = clean_df.sort_values(
        ["last_updated", "_row_order"]
    )

    stale_key_duplicates_dropped = clean_df["subscriber_id"].duplicated().sum()

    clean_df = clean_df.drop_duplicates(
        subset="subscriber_id",
        keep="last"
    ).copy()

    clean_df = clean_df.drop(columns="_row_order")

    print("Stale key duplicates removed:", stale_key_duplicates_dropped)
    plans = pd.read_csv(
        "data/plans.csv",
        dtype=str,
        keep_default_na=False
    )

    valid_plan_ids = set(plans["plan_id"])
    rejected_rows = []
    missing_plan = clean_df["plan_id"].isna()

    unknown_plan = (
        clean_df["plan_id"].notna()
        & ~clean_df["plan_id"].isin(valid_plan_ids)
    )
    for _, row in clean_df[missing_plan].iterrows():
        rejected_rows.append({
            "entity": "subscriber",
            "record_id": row["subscriber_id"],
            "reason": "missing_plan_id"
        })

    for _, row in clean_df[unknown_plan].iterrows():
        rejected_rows.append({
            "entity": "subscriber",
            "record_id": row["subscriber_id"],
            "reason": "unknown_plan_id"
        })
    rejected_subscribers = int(missing_plan.sum() + unknown_plan.sum())

    clean_df = clean_df[~(missing_plan | unknown_plan)].copy()

    print("Rejected subscribers:", rejected_subscribers)
    print("Remaining subscribers:", len(clean_df))
    numeric_columns = [
        "tenure_months",
        "monthly_charges_inr",
        "support_calls_30d"
    ]

    for col in numeric_columns:
        clean_df[col] = pd.to_numeric(clean_df[col], errors="coerce")
    invalid_tenure = (
        (clean_df["tenure_months"] < 1)
        | (clean_df["tenure_months"] > 72)
    )

    invalid_charges = clean_df["monthly_charges_inr"] <= 0

    clean_df.loc[invalid_tenure, "tenure_months"] = pd.NA
    clean_df.loc[invalid_charges, "monthly_charges_inr"] = pd.NA
    clean_df["tenure_months_imputed"] = clean_df["tenure_months"].isna()

    clean_df["monthly_charges_inr_imputed"] = clean_df["monthly_charges_inr"].isna()

    clean_df["support_calls_30d_imputed"] = clean_df["support_calls_30d"].isna()
    tenure_median = clean_df["tenure_months"].median()

    clean_df["tenure_months"] = clean_df["tenure_months"].fillna(
        tenure_median
    )
    calls_median = clean_df["support_calls_30d"].median()

    clean_df["support_calls_30d"] = clean_df["support_calls_30d"].fillna(
        calls_median
    )
    plan_medians = clean_df.groupby("plan_id")["monthly_charges_inr"].transform("median")

    clean_df["monthly_charges_inr"] = clean_df["monthly_charges_inr"].fillna(
        plan_medians
    )
    print("Tenure values imputed:", clean_df["tenure_months_imputed"].sum())

    print("Monthly charges imputed:", clean_df["monthly_charges_inr_imputed"].sum())

    print("Support calls imputed:", clean_df["support_calls_30d_imputed"].sum())
    parsed_dates = pd.to_datetime(
        clean_df["signup_date"],
        errors="coerce"
    )

    clean_df["signup_date_invalid"] = parsed_dates.isna()

    clean_df["signup_date"] = parsed_dates.dt.strftime(
        "%Y-%m-%d"
    ).fillna("")
    print(
        "Invalid signup dates:",
        clean_df["signup_date_invalid"].sum()
    )
    total_billed = pd.to_numeric(
        clean_df["total_billed_inr"],
        errors="coerce"
    )

    expected_billed = (
        clean_df["tenure_months"] * clean_df["monthly_charges_inr"]
    )

    clean_df["billing_mismatch"] = (
        total_billed.notna()
        & ~clean_df["tenure_months_imputed"]
        & ~clean_df["monthly_charges_inr_imputed"]
        & (total_billed != expected_billed)
    )
    print(
        "Billing mismatches flagged:",
        clean_df["billing_mismatch"].sum()
    )
    final_columns = [
        "subscriber_id",
        "name",
        "phone",
        "city",
        "plan_id",
        "contract",
        "tenure_months",
        "monthly_charges_inr",
        "support_calls_30d",
        "autopay",
        "signup_date",
        "cancellation_reason",
        "retention_offer_declined",
        "churned",
        "tenure_months_imputed",
        "monthly_charges_inr_imputed",
        "support_calls_30d_imputed",
        "billing_mismatch",
        "signup_date_invalid"
    ]

    clean_df = clean_df[final_columns].copy()
    clean_df = clean_df.sort_values(
        "subscriber_id"
    ).reset_index(drop=True)

    integer_columns = [
        "tenure_months",
        "support_calls_30d",
        "retention_offer_declined",
        "churned"
    ]

    for col in integer_columns:
        clean_df[col] = clean_df[col].astype(int)
    import os

    os.makedirs("data/clean", exist_ok=True)

    clean_df.to_csv(
        "data/clean/subscribers.csv",
        index=False
    )
    return (
        clean_df,
        rejected_rows,
        exact_duplicates_dropped,
        stale_key_duplicates_dropped,
        rejected_subscribers
    )
clean_df, rejected_rows, exact_duplicates_dropped, stale_key_duplicates_dropped, rejected_subscribers = clean_subscribers()
print("Cleaned subscribers saved successfully!")
print("Final shape:", clean_df.shape)
check_df = pd.read_csv(
    "data/clean/subscribers.csv",
    dtype=str,
    keep_default_na=False
)

print("\n--- FINAL DATA QUALITY CHECK ---")

print("Shape:", check_df.shape)

print("Duplicate subscriber IDs:",
      check_df["subscriber_id"].duplicated().sum())

print("Duplicate phone numbers:",
      check_df["phone"].duplicated().sum())

print("Distinct cities:",
      check_df["city"].nunique())

print("Distinct contracts:",
      check_df["contract"].unique())

print("Total churned subscribers:",
      pd.to_numeric(check_df["churned"]).sum())

print("Autopay Yes count:",
      (check_df["autopay"] == "Yes").sum())
with open("outputs/unique_tickets.json", "r", encoding="utf-8") as f:
    ticket_rows = json.load(f)

tickets_df = pd.DataFrame(ticket_rows)

print("\n--- TICKET DATA ---")
print("Shape:", tickets_df.shape)
print("Columns:", tickets_df.columns.tolist())
print(tickets_df.head())
valid_subscribers = set(clean_df["subscriber_id"])

orphan_tickets = ~tickets_df["subscriber_id"].isin(valid_subscribers)

print("Orphan tickets:", orphan_tickets.sum())
for _, row in tickets_df[orphan_tickets].iterrows():
    rejected_rows.append({
        "entity": "ticket",
        "record_id": row["ticket_id"],
        "reason": "orphan_subscriber"
    })
rejected_tickets = int(orphan_tickets.sum())

tickets_df = tickets_df[~orphan_tickets].copy()

print("Rejected tickets:", rejected_tickets)
print("Remaining tickets:", len(tickets_df))
tickets_df["created_at"] = pd.to_datetime(
    tickets_df["created_at"],
    errors="coerce"
)

print(
    "Unparseable ticket dates:",
    tickets_df["created_at"].isna().sum()
)
print(
    "Missing resolution hours:",
    tickets_df["resolution_hours"].isna().sum()
)

print(
    "Empty resolution hours:",
    (tickets_df["resolution_hours"] == "").sum()
)
tickets_df["resolution_hours"] = (
    tickets_df["resolution_hours"].astype("object").fillna("")
)
tickets_df = tickets_df.sort_values(
    "ticket_id"
).reset_index(drop=True)

os.makedirs("data/clean", exist_ok=True)

tickets_df.to_csv(
    "data/clean/tickets.csv",
    index=False
)

print("Cleaned tickets saved:", tickets_df.shape)
print("Open tickets:", (tickets_df["resolution_hours"] == "").sum())
usage_df = pd.read_csv(
    "data/monthly_usage.csv",
    dtype=str,
    keep_default_na=False
)

print("\n--- MONTHLY USAGE DATA ---")
print("Shape:", usage_df.shape)
print("Columns:", usage_df.columns.tolist())
print(usage_df.head())

orphan_usage = ~usage_df["subscriber_id"].isin(valid_subscribers)


for _, row in usage_df[orphan_usage].iterrows():
    rejected_rows.append({
        "entity": "monthly_usage",
        "record_id": f"{row['subscriber_id']}|{row['month']}",
        "reason": "orphan_subscriber"
    })


rejected_usage_rows = int(orphan_usage.sum())


usage_df = usage_df[~orphan_usage].copy()


usage_df.to_csv("data/clean/monthly_usage.csv", index=False)

print("\n--- CLEANED MONTHLY USAGE ---")
print("Rejected usage rows:", rejected_usage_rows)
print("Remaining usage rows:", len(usage_df))
rejected_df = pd.DataFrame(
    rejected_rows,
    columns=["entity", "record_id", "reason"]
)

rejected_df.to_csv(
    "outputs/rejected_rows.csv",
    index=False
)

print("\n--- REJECTED ROWS REPORT ---")
print(rejected_df["entity"].value_counts())
print("Total rejected rows:", len(rejected_df))
print("\n--- CLEANING COUNTS ---")
print("Exact duplicates:", exact_duplicates_dropped)
print("Stale duplicates:", stale_key_duplicates_dropped)
print("Rejected subscribers:", rejected_subscribers)
print("Imputed tenure:", clean_df["tenure_months_imputed"].sum())
print("Imputed charges:", clean_df["monthly_charges_inr_imputed"].sum())
print("Imputed support calls:", clean_df["support_calls_30d_imputed"].sum())
print("Billing mismatches:", clean_df["billing_mismatch"].sum())
print("Invalid signup dates:", clean_df["signup_date_invalid"].sum())
print("Rejected tickets:", rejected_tickets)
print("Rejected usage:", rejected_usage_rows)

import hashlib


with open("data/clean/subscribers.csv", "rb") as f:
    sha256_run1 = hashlib.sha256(f.read()).hexdigest()
clean_df_2, rejected_rows_2, *_ = clean_subscribers()

with open("data/clean/subscribers.csv", "rb") as f:
    sha256_run2 = hashlib.sha256(f.read()).hexdigest()

print("First hash:", sha256_run1)
print("Second hash:", sha256_run2)
print("Hashes match:", sha256_run1 == sha256_run2)


clean_log = {
    "exact_duplicates_dropped": int(exact_duplicates_dropped),
    "stale_key_duplicates_dropped": int(stale_key_duplicates_dropped),
    "rejected_subscribers": int(rejected_subscribers),
    "imputed_tenure_months": int(clean_df["tenure_months_imputed"].sum()),
    "imputed_monthly_charges_inr": int(clean_df["monthly_charges_inr_imputed"].sum()),
    "imputed_support_calls_30d": int(clean_df["support_calls_30d_imputed"].sum()),
    "billing_mismatch_flagged": int(clean_df["billing_mismatch"].sum()),
    "signup_date_invalid_flagged": int(clean_df["signup_date_invalid"].sum()),
    "subscribers_out": len(clean_df),
    "tickets_out": len(tickets_df),
    "usage_rows_out": len(usage_df),
    "rejected_tickets": int(rejected_tickets),
    "rejected_usage_rows": int(rejected_usage_rows),
    "sha256_run1": sha256_run1,
    "sha256_run2": sha256_run2
}


with open("outputs/clean_log.json", "w", encoding="utf-8") as f:
    json.dump(clean_log, f, indent=4)

print("\nClean log saved successfully!")

eligible_df = clean_df[
    clean_df["monthly_charges_inr_imputed"] == False
].copy()


eligible_df = eligible_df.sort_values("subscriber_id").reset_index(drop=True)

print("\n--- IMPUTATION EXPERIMENT ---")
print("Eligible subscribers:", len(eligible_df))
print(eligible_df[["subscriber_id", "plan_id", "monthly_charges_inr"]].head())
import random


rng = random.Random(7)
sample_indices = rng.sample(range(len(eligible_df)), 200)


actual_charges = eligible_df.loc[
    sample_indices, "monthly_charges_inr"
].copy()

print("Selected subscribers:", len(sample_indices))
print("Sample actual charges:")
print(actual_charges.head())

training_df = eligible_df.drop(index=sample_indices).copy()

print("Training subscribers:", len(training_df))
print("Hidden charges:", len(actual_charges))

global_mean = training_df["monthly_charges_inr"].mean()


global_median = training_df["monthly_charges_inr"].median()


plan_medians = training_df.groupby("plan_id")["monthly_charges_inr"].median()

print("\n--- IMPUTATION VALUES ---")
print("Global mean:", global_mean)
print("Global median:", global_median)
print("\nPlan-wise medians:")
print(plan_medians)
import numpy as np


mean_predictions = np.full(200, global_mean)


median_predictions = np.full(200, global_median)


plan_predictions = eligible_df.loc[
    sample_indices, "plan_id"
].map(plan_medians)


mean_mae = np.mean(np.abs(actual_charges.values - mean_predictions))
median_mae = np.mean(np.abs(actual_charges.values - median_predictions))
plan_mae = np.mean(np.abs(actual_charges.values - plan_predictions.values))

print("\n--- MAE RESULTS ---")
print("Global mean MAE:", mean_mae)
print("Global median MAE:", median_mae)
print("Plan median MAE:", plan_mae)
results_df = pd.DataFrame({
    "strategy": ["global_mean", "global_median", "plan_median"],
    "mae_inr": [mean_mae, median_mae, plan_mae]
})

results_df.to_csv(
    "outputs/imputation_experiment.csv",
    index=False
)

print("\nImputation experiment saved successfully!")
print(results_df)
