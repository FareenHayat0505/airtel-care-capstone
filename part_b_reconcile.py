import sqlite3
import pandas as pd
import numpy as np
import duckdb
import time
import re

# Load database tables
conn = sqlite3.connect("data/care.db")

plans = pd.read_sql_query("SELECT * FROM plans", conn)
subscribers = pd.read_sql_query("SELECT * FROM subscribers", conn)
tickets = pd.read_sql_query("SELECT * FROM tickets", conn)
agents = pd.read_sql_query("SELECT * FROM agents", conn)
monthly_usage = pd.read_sql_query(
    "SELECT * FROM monthly_usage", conn
)

# Load SQLite query outputs
sql_outputs = {}

query_names = [
    "q02_plan_summary",
    "q03_plan_leftjoin",
    "q05_set_operations",
    "q07_top_per_city",
    "q08_usage_trend"
]

for name in query_names:
    sql_outputs[name] = pd.read_csv(
        f"outputs/sql_{name}.csv"
    )

print("Tables loaded:")
print("Plans:", plans.shape)
print("Subscribers:", subscribers.shape)
print("Tickets:", tickets.shape)
print("Agents:", agents.shape)
print("Monthly usage:", monthly_usage.shape)

print("\nSQL outputs loaded:")
for name, df in sql_outputs.items():
    print(name, df.shape)

conn.close()

# q02: Reproduce plan summary using pandas

plan_summary = (
    subscribers.groupby("plan_id")
    .agg(
        subscribers=("subscriber_id", "count"),
        avg_charges_inr=("monthly_charges_inr", "mean"),
        churned=("churned", "sum")
    )
    .reset_index()
)

plan_summary["churn_rate_pct"] = (
    100 * plan_summary["churned"]
    / plan_summary["subscribers"]
).round(2)

plan_summary["avg_charges_inr"] = (
    plan_summary["avg_charges_inr"].round(2)
)

plan_summary = plan_summary[
    ["plan_id", "subscribers", "avg_charges_inr", "churn_rate_pct"]
].sort_values("plan_id").reset_index(drop=True)

# Compare pandas with SQLite
sql_q02 = sql_outputs["q02_plan_summary"]

print("\nq02 SQLite vs pandas:")
print("SQLite:")
print(sql_q02)

print("\nPandas:")
print(plan_summary)

print(
    "\nExact match:",
    sql_q02.equals(plan_summary)
)

# q03: Reproduce LEFT JOIN using pandas

plan_leftjoin = (
    plans[["plan_id", "plan_name"]]
    .merge(
        subscribers[["subscriber_id", "plan_id"]],
        on="plan_id",
        how="left"
    )
    .groupby(["plan_id", "plan_name"], as_index=False)
    .agg(subscribers=("subscriber_id", "count"))
    .sort_values("plan_id")
    .reset_index(drop=True)
)

sql_q03 = sql_outputs["q03_plan_leftjoin"]

print("\nq03 SQLite vs pandas:")
print("SQLite:")
print(sql_q03)

print("\nPandas:")
print(plan_leftjoin)

print("\nExact match:", sql_q03.equals(plan_leftjoin))

# q05: Reproduce set operations using Python sets

billing = set(
    tickets.loc[
        tickets["category"] == "billing",
        "subscriber_id"
    ].dropna()
)

router = set(
    tickets.loc[
        tickets["category"] == "router",
        "subscriber_id"
    ].dropna()
)

set_results = pd.DataFrame([{
    "n_union_all": len(billing) + len(router),
    "n_union": len(billing | router),
    "n_intersect": len(billing & router),
    "n_billing_only": len(billing - router)
}])

sql_q05 = sql_outputs["q05_set_operations"]

print("\nq05 SQLite vs pandas:")
print("SQLite:")
print(sql_q05)

print("\nPandas:")
print(set_results)

print("\nExact match:", sql_q05.equals(set_results))


# q07: Reproduce window functions using pandas

ranked = subscribers[
    ["city", "subscriber_id", "monthly_charges_inr"]
].copy()

ranked["row_num"] = (
    ranked.groupby("city")["monthly_charges_inr"]
    .rank(method="first", ascending=False)
    .astype(int)
)

ranked["rnk"] = (
    ranked.groupby("city")["monthly_charges_inr"]
    .rank(method="min", ascending=False)
    .astype(int)
)

ranked["dense_rnk"] = (
    ranked.groupby("city")["monthly_charges_inr"]
    .rank(method="dense", ascending=False)
    .astype(int)
)

ranked["city_avg_charges_inr"] = (
    ranked.groupby("city")["monthly_charges_inr"]
    .transform("mean")
)

pandas_q07 = (
    ranked[ranked["row_num"] <= 3]
    .sort_values(["city", "row_num"])
    .reset_index(drop=True)
)

sql_q07 = sql_outputs["q07_top_per_city"]

print("\nq07 SQLite vs pandas:")
print("SQLite shape:", sql_q07.shape)
print("Pandas shape:", pandas_q07.shape)

columns = [
    "city",
    "subscriber_id",
    "monthly_charges_inr",
    "row_num",
    "rnk",
    "dense_rnk",
    "city_avg_charges_inr"
]

print(
    "\nMatch:",
    all(
        np.allclose(
            sql_q07[col].astype(float),
            pandas_q07[col].astype(float),
            atol=0.01 + 1e-9,
            rtol=0
        )
        if col not in ["city", "subscriber_id"]
        else sql_q07[col].equals(pandas_q07[col])
        for col in columns
    )
)

# q08: Reproduce usage trends using pandas

usage = monthly_usage.copy()

usage = usage.sort_values(
    ["subscriber_id", "month"]
).reset_index(drop=True)

usage["previous_month_usage"] = (
    usage.groupby("subscriber_id")["data_gb"].shift(1)
)

usage["usage_3m_avg_gb"] = (
    usage.groupby("subscriber_id")["data_gb"]
    .transform(lambda x: x.rolling(3, min_periods=1).mean())
)

usage["usage_change_pct"] = (
    100 * (
        usage["data_gb"] - usage["previous_month_usage"]
    ) / usage["previous_month_usage"]
)

pandas_q08 = usage[usage["month"] == "2026-10"].copy()

pandas_q08 = pandas_q08.rename(
    columns={"data_gb": "usage_oct_gb"}
)

pandas_q08["usage_sep_gb"] = pandas_q08[
    "previous_month_usage"
]

pandas_q08["usage_change_pct"] = (
    pandas_q08["usage_change_pct"].round(2)
)

pandas_q08["usage_3m_avg_gb"] = (
    pandas_q08["usage_3m_avg_gb"].round(2)
)

pandas_q08 = pandas_q08[
    [
        "subscriber_id",
        "usage_oct_gb",
        "usage_sep_gb",
        "usage_change_pct",
        "usage_3m_avg_gb"
    ]
].sort_values("subscriber_id").reset_index(drop=True)

sql_q08 = sql_outputs["q08_usage_trend"]

numeric_columns = [
    "usage_oct_gb",
    "usage_sep_gb",
    "usage_change_pct",
    "usage_3m_avg_gb"
]

match = (
    sql_q08["subscriber_id"].equals(
        pandas_q08["subscriber_id"]
    )
    and all(
        np.allclose(
            sql_q08[col].astype(float),
            pandas_q08[col].astype(float),
            atol=0.01 + 1e-9,
            rtol=0,
            equal_nan=True
        )
        for col in numeric_columns
    )
)

print("\nq08 SQLite vs pandas:")
print("SQLite shape:", sql_q08.shape)
print("Pandas shape:", pandas_q08.shape)
print("Match:", match)

# q07: Reproduce ranking using DuckDB

duckdb_q07 = duckdb.sql("""
    SELECT
        city,
        subscriber_id,
        monthly_charges_inr,

        ROW_NUMBER() OVER (
            PARTITION BY city
            ORDER BY monthly_charges_inr DESC, subscriber_id ASC
        ) AS row_num,

        RANK() OVER (
            PARTITION BY city
            ORDER BY monthly_charges_inr DESC
        ) AS rnk,

        DENSE_RANK() OVER (
            PARTITION BY city
            ORDER BY monthly_charges_inr DESC
        ) AS dense_rnk,

        AVG(monthly_charges_inr) OVER (
            PARTITION BY city
        ) AS city_avg_charges_inr

    FROM subscribers
""").df()

duckdb_q07 = (
    duckdb_q07[duckdb_q07["row_num"] <= 3]
    .sort_values(["city", "row_num"])
    .reset_index(drop=True)
)

match_duckdb = all(
    np.allclose(
        sql_q07[col].astype(float),
        duckdb_q07[col].astype(float),
        atol=0.01 + 1e-9,
        rtol=0
    )
    if col not in ["city", "subscriber_id"]
    else sql_q07[col].equals(duckdb_q07[col])
    for col in columns
)

print("\nq07 SQLite vs DuckDB:")
print("SQLite shape:", sql_q07.shape)
print("DuckDB shape:", duckdb_q07.shape)
print("Match:", match_duckdb)

# SQLite rounds half away from zero, while pandas uses
# bankers' rounding. For q08, subscriber S1861 has a
# difference of 0.010000000000001563 due to floating-point
# representation (-15.63 in SQLite vs -15.62 in pandas).

# Final reconciliation report

q07_pandas_match = all(
    np.allclose(
        sql_q07[col].astype(float),
        pandas_q07[col].astype(float),
        atol=0.01 + 1e-9,
        rtol=0
    )
    if col not in ["city", "subscriber_id"]
    else sql_q07[col].equals(pandas_q07[col])
    for col in columns
)

reconciliation = pd.DataFrame([
    ["q02", "pandas", len(sql_q02), len(plan_summary),
     sql_q02.equals(plan_summary)],

    ["q03", "pandas", len(sql_q03), len(plan_leftjoin),
     sql_q03.equals(plan_leftjoin)],

    ["q05", "pandas", len(sql_q05), len(set_results),
     sql_q05.equals(set_results)],

    ["q07", "pandas", len(sql_q07), len(pandas_q07),
     q07_pandas_match],

    ["q08", "pandas", len(sql_q08), len(pandas_q08),
     match],

    ["q07", "duckdb", len(sql_q07), len(duckdb_q07),
     match_duckdb]
], columns=[
    "query", "engine", "rows_sql", "rows_other", "match"
])

reconciliation.to_csv(
    "outputs/sql_pandas_reconciliation.csv",
    index=False
)

print("\nReconciliation report:")
print(reconciliation)


# Engine timing comparison

def measure_time(function):
    start = time.perf_counter()
    function()
    return time.perf_counter() - start


# Read named SQL queries
query_text = open("queries.sql", encoding="utf-8").read()
parts = re.split(
    r"^-- name: (\w+)\s*$",
    query_text,
    flags=re.M
)

sql_queries = {
    name: sql.strip().rstrip(";")
    for name, sql in zip(parts[1::2], parts[2::2])
}


# Pandas q07
def pandas_q07_run():
    temp = subscribers[
        ["city", "subscriber_id", "monthly_charges_inr"]
    ].copy()

    temp["row_num"] = (
        temp.groupby("city")["monthly_charges_inr"]
        .rank(method="first", ascending=False)
    )

    temp["rnk"] = (
        temp.groupby("city")["monthly_charges_inr"]
        .rank(method="min", ascending=False)
    )

    temp["dense_rnk"] = (
        temp.groupby("city")["monthly_charges_inr"]
        .rank(method="dense", ascending=False)
    )

    temp["city_avg_charges_inr"] = (
        temp.groupby("city")["monthly_charges_inr"]
        .transform("mean")
    )

    return temp[temp["row_num"] <= 3]


# Pandas q08
def pandas_q08_run():
    temp = monthly_usage.sort_values(
        ["subscriber_id", "month"]
    ).copy()

    grouped = temp.groupby("subscriber_id")["data_gb"]

    temp["previous_month_usage"] = grouped.shift(1)

    temp["usage_3m_avg_gb"] = grouped.transform(
        lambda x: x.rolling(3, min_periods=1).mean()
    )

    temp["usage_change_pct"] = (
        100 * (
            temp["data_gb"] - temp["previous_month_usage"]
        ) / temp["previous_month_usage"]
    )

    return temp[temp["month"] == "2026-10"]


# DuckDB q07
def duckdb_q07_run():
    return duckdb.sql("""
        SELECT
            city,
            subscriber_id,
            monthly_charges_inr,

            ROW_NUMBER() OVER (
                PARTITION BY city
                ORDER BY monthly_charges_inr DESC, subscriber_id
            ) AS row_num,

            RANK() OVER (
                PARTITION BY city
                ORDER BY monthly_charges_inr DESC
            ) AS rnk,

            DENSE_RANK() OVER (
                PARTITION BY city
                ORDER BY monthly_charges_inr DESC
            ) AS dense_rnk,

            AVG(monthly_charges_inr) OVER (
                PARTITION BY city
            ) AS city_avg_charges_inr

        FROM subscribers
        QUALIFY row_num <= 3
        ORDER BY city, row_num
    """).df()


# DuckDB q08
def duckdb_q08_run():
    return duckdb.sql("""
        WITH trends AS (
            SELECT
                subscriber_id,
                month,
                data_gb,

                LAG(data_gb) OVER (
                    PARTITION BY subscriber_id
                    ORDER BY month
                ) AS usage_sep_gb,

                AVG(data_gb) OVER (
                    PARTITION BY subscriber_id
                    ORDER BY month
                    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
                ) AS usage_3m_avg_gb

            FROM monthly_usage
        )

        SELECT
            subscriber_id,
            data_gb AS usage_oct_gb,
            usage_sep_gb,

            ROUND(
                100.0 * (data_gb - usage_sep_gb)
                / NULLIF(usage_sep_gb, 0), 2
            ) AS usage_change_pct,

            ROUND(usage_3m_avg_gb, 2) AS usage_3m_avg_gb

        FROM trends
        WHERE month = '2026-10'
        ORDER BY subscriber_id
    """).df()


# Engine timing comparison

timings = []

for query_name, pandas_function, duckdb_function in [
    ("q07", pandas_q07_run, duckdb_q07_run),
    ("q08", pandas_q08_run, duckdb_q08_run)
]:

    full_query_name = (
        "q07_top_per_city"
        if query_name == "q07"
        else "q08_usage_trend"
    )

    sqlite_time = measure_time(
        lambda: pd.read_sql_query(
            sql_queries[full_query_name],
            sqlite3.connect("data/care.db")
        )
    )

    pandas_time = measure_time(pandas_function)

    duckdb_time = measure_time(duckdb_function)

    timings.extend([
        ["sqlite", query_name, sqlite_time],
        ["pandas", query_name, pandas_time],
        ["duckdb", query_name, duckdb_time]
    ])


engine_comparison = pd.DataFrame(
    timings,
    columns=["engine", "query", "seconds"]
)

engine_comparison.to_csv(
    "outputs/engine_comparison.csv",
    index=False
)

print("\nEngine comparison:")
print(engine_comparison)
