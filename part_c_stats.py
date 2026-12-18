import os
import pandas as pd
import numpy as np

os.makedirs("outputs", exist_ok=True)

# Load clean tickets
tickets = pd.read_csv("data/clean/tickets.csv")

# Keep only closed tickets
closed = tickets[tickets["resolution_hours"].notna()].copy()

# Resolution hours as a numeric series
hours = closed["resolution_hours"].astype(float)

# Descriptive statistics
descriptives = {
    "n": len(hours),
    "mean": hours.mean(),
    "median": hours.median(),
    "std_sample": hours.std(ddof=1),
    "std_population": hours.std(ddof=0),
    "skew": hours.skew(),
    "q1": hours.quantile(0.25),
    "q3": hours.quantile(0.75)
}

descriptives_df = pd.DataFrame(
    descriptives.items(),
    columns=["metric", "value"]
)

descriptives_df.to_csv(
    "outputs/descriptives.csv",
    index=False
)

# Outlier detection using IQR
q1 = hours.quantile(0.25)
q3 = hours.quantile(0.75)
iqr = q3 - q1

outlier_results = []

for multiplier in [1.0, 1.5, 3.0]:
    upper_fence = q3 + multiplier * iqr

    count = (hours > upper_fence).sum()

    outlier_results.append({
        "method": "IQR",
        "parameter": multiplier,
        "count": int(count)
    })

# Outlier detection using population z-score
population_std = hours.std(ddof=0)

z_scores = (hours - hours.mean()) / population_std

z_count = (z_scores.abs() > 3).sum()

outlier_results.append({
    "method": "z-score",
    "parameter": 3,
    "count": int(z_count)
})

outliers_df = pd.DataFrame(outlier_results)

outliers_df.to_csv(
    "outputs/outliers.csv",
    index=False
)

print("Closed tickets:", len(closed))
print("\nDescriptive statistics:")
print(descriptives_df)

print("\nOutlier results:")
print(outliers_df)
# TASK 2: Sampling and the central limit theorem

# Population values
population_mean = hours.mean()
population_city_shares = closed["city"].value_counts(normalize=True)

# Three sampling methods
srs = closed.sample(400, random_state=7)

stratified = closed.groupby(
    "city", group_keys=False
).sample(
    frac=400 / len(closed),
    random_state=7
)

convenience = closed.sort_values(
    ["city", "ticket_id"]
).head(400)


# Calculating sampling metrics
def calculate_sampling_metrics(sample, method):

    sample_mean = sample["resolution_hours"].mean()

    sample_city_shares = sample["city"].value_counts(
        normalize=True
    )

    city_tvd = 0.5 * (
        population_city_shares
        .sub(sample_city_shares, fill_value=0)
        .abs()
        .sum()
    )

    return {
        "method": method,
        "n": len(sample),
        "mean_error": abs(sample_mean - population_mean),
        "city_tvd": city_tvd
    }


sampling_results = [
    calculate_sampling_metrics(srs, "srs"),
    calculate_sampling_metrics(stratified, "stratified"),
    calculate_sampling_metrics(convenience, "convenience")
]

sampling_df = pd.DataFrame(sampling_results)

sampling_df.to_csv(
    "outputs/sampling.csv",
    index=False
)
# Repeated sampling experiment: 1,000 draws
if closed["city"].isna().any():
    raise ValueError("City column contains missing values.")

sample_size = 400
number_of_draws = 1000

# Calculate proportional sample allocation for each city
city_counts = closed["city"].value_counts().sort_index()

raw_allocation = city_counts / len(closed) * sample_size
allocation = np.floor(raw_allocation).astype(int)

# Distribute remaining places using the largest fractional remainders
remaining = sample_size - allocation.sum()

remainders = (raw_allocation - allocation).sort_values(
    ascending=False,
    kind="stable"
)

for city in remainders.index[:remaining]:
    allocation.loc[city] += 1

repeated_results = []

for seed in range(number_of_draws):

    # Simple random sampling
    srs_sample = closed.sample(
        n=sample_size,
        random_state=seed
    )

    repeated_results.append({
        **calculate_sampling_metrics(srs_sample, "srs"),
        "seed": seed
    })

    # Proportionate stratified sampling
    stratified_parts = []

    for city_index, (city, group) in enumerate(
        closed.groupby("city", sort=True)
    ):
        city_sample = group.sample(
            n=int(allocation.loc[city]),
            random_state=seed + city_index
        )

        stratified_parts.append(city_sample)

    stratified_sample = pd.concat(stratified_parts)

    repeated_results.append({
        **calculate_sampling_metrics(
            stratified_sample,
            "stratified"
        ),
        "seed": seed
    })


# Save individual results for all 1,000 draws
repeated_df = pd.DataFrame(repeated_results)

repeated_df.to_csv(
    "outputs/repeated_sampling.csv",
    index=False
)


# Calculate average errors across all draws
repeated_summary = repeated_df.groupby("method").agg(
    average_absolute_mean_error=("mean_error", "mean"),
    average_city_tvd=("city_tvd", "mean"),
    number_of_draws=("seed", "count")
).reset_index()

repeated_summary.to_csv(
    "outputs/repeated_sampling_summary.csv",
    index=False
)

print("\nRepeated sampling results (1,000 draws):")
print(repeated_summary)



# Central limit theorem simulation
rng = np.random.default_rng(42)

values = hours.to_numpy()

sample_means = []

for _ in range(500):
    sample = rng.choice(
        values,
        size=50,
        replace=True
    )

    sample_means.append(sample.mean())


# Calculate CLT metrics
empirical_sd = np.std(sample_means, ddof=1)

theoretical_se = hours.std(ddof=0) / np.sqrt(50)

clt_results = {
    "empirical_sd_of_means": empirical_sd,
    "theoretical_se": theoretical_se,
    "ratio": empirical_sd / theoretical_se,
    "skew_of_means": pd.Series(sample_means).skew(),
    "skew_of_population": hours.skew()
}

import json

with open("outputs/clt.json", "w") as f:
    json.dump(clt_results, f, indent=4)


print("\nSampling results:")
print(sampling_df)

print("\nCLT results:")
print(clt_results)
from scipy import stats

# T1
n = len(hours)
mean = hours.mean()
std = hours.std(ddof=1)

t_statistic = (mean - 24) / (std / np.sqrt(n))
p_value = 2 * stats.t.sf(abs(t_statistic), df=n - 1)

print("\nT1: One-sample t-test")
print("Statistic:", t_statistic)
print("Degrees of freedom:", n - 1)
print("P-value:", p_value)
tickets["created_at"] = pd.to_datetime(tickets["created_at"])

closed = tickets[tickets["resolution_hours"].notna()].copy()

closed["day"] = closed["created_at"].dt.day_of_week
weekday = closed.loc[closed["day"] < 5, "resolution_hours"].astype(float)
weekend = closed.loc[closed["day"] >= 5, "resolution_hours"].astype(float)

n1 = len(weekday)
n2 = len(weekend)

mean1 = weekday.mean()
mean2 = weekend.mean()

s1 = weekday.std(ddof=1)
s2 = weekend.std(ddof=1)

t_statistic = (mean1 - mean2) / np.sqrt((s1**2 / n1) + (s2**2 / n2))

df = n1 + n2 - 2
p_value = 2 * stats.t.sf(abs(t_statistic), df=df)

print("\nT2: Weekday vs Weekend")
print("Weekday tickets:", n1)
print("Weekend tickets:", n2)
print("Weekday mean:", mean1)
print("Weekend mean:", mean2)
print("Statistic:", t_statistic)
print("Degrees of freedom:", df)
print("P-value:", p_value)
agents = pd.read_csv("data/agents.csv")

differences = agents["hours_before"] - agents["hours_after"]

n = len(differences)
mean_diff = differences.mean()
std_diff = differences.std(ddof=1)

t_statistic = mean_diff / (std_diff / np.sqrt(n))
df = n - 1
p_value = 2 * stats.t.sf(abs(t_statistic), df=df)

print("\nT3: Paired t-test")
print("Agents:", n)
print("Mean difference:", mean_diff)
print("Statistic:", t_statistic)
print("Degrees of freedom:", df)
print("P-value:", p_value)
metro_cities = ["Bengaluru", "Delhi", "Hyderabad", "Mumbai"]

metro = closed[closed["city"].isin(metro_cities)].copy()

groups = [
    metro.loc[metro["city"] == city, "resolution_hours"].astype(float)
    for city in metro_cities
]

f_statistic, p_value = stats.f_oneway(*groups)

print("\nT4: One-way ANOVA")
print("City sample sizes:", [len(group) for group in groups])
print("F-statistic:", f_statistic)
print("Degrees of freedom:", len(groups) - 1)
print("P-value:", p_value)
contingency_table = pd.crosstab(metro["city"], metro["channel"])

chi_statistic, p_value, df, expected = stats.chi2_contingency(
    contingency_table,
    correction=False
)

print("\nT5: Chi-square test")
print("Contingency table:")
print(contingency_table)
print("Chi-square statistic:", chi_statistic)
print("Degrees of freedom:", df)
print("P-value:", p_value)
hypothesis_results = [
    {
        "test_id": "T1",
        "description": "One-sample t-test: mean resolution time vs 24 hours",
        "statistic": 7.304176284104493,
        "df": 3491,
        "p_value": 3.4391931805542524e-13
    },
    {
        "test_id": "T2",
        "description": "Weekday vs weekend resolution time",
        "statistic": -1.341318563287468,
        "df": 3490,
        "p_value": 0.17990432259572073
    },
    {
        "test_id": "T3",
        "description": "Paired agent resolution time before vs after",
        "statistic": 4.818961631162931,
        "df": 29,
        "p_value": 4.194968268798847e-05
    },
    {
        "test_id": "T4",
        "description": "One-way ANOVA across four metro cities",
        "statistic": 12.381246932660217,
        "df": 3,
        "p_value": 4.9639262232253783e-08
    },
    {
        "test_id": "T5",
        "description": "Chi-square independence: city vs channel",
        "statistic": 42.39083903174848,
        "df": 6,
        "p_value": 1.53930138850566e-07
    }
]

for result in hypothesis_results:
    result["decision"] = (
        "reject_H0" if result["p_value"] < 0.05
        else "fail_to_reject_H0"
    )

pd.DataFrame(hypothesis_results).to_csv(
    "outputs/hypothesis_tests.csv",
    index=False
)
confidence_results = []

for city in metro_cities:
    city_hours = metro.loc[
        metro["city"] == city, "resolution_hours"
    ].astype(float)

    n = len(city_hours)
    mean = city_hours.mean()
    std = city_hours.std(ddof=1)

    t_critical = stats.t.ppf(0.975, df=n - 1)
    margin = t_critical * std / np.sqrt(n)

    confidence_results.append({
        "city": city,
        "n": n,
        "mean": mean,
        "ci_low": mean - margin,
        "ci_high": mean + margin
    })

confidence_df = pd.DataFrame(confidence_results)
confidence_df.to_csv(
    "outputs/confidence_intervals.csv",
    index=False
)

print("\n95% Confidence Intervals:")
print(confidence_df)
population = hours.to_numpy()
error_rate_results = []

scenarios = [
    (24, 40),
    (28, 40),
    (24, 160),
    (28, 160)
]

for true_mean, sample_size in scenarios:
    shifted_population = population + (true_mean - population.mean())
    rng = np.random.default_rng(11)
    rejections = 0

    for _ in range(2000):
        sample = rng.choice(
            shifted_population,
            size=sample_size,
            replace=True
        )

        sample_mean = sample.mean()
        sample_std = sample.std(ddof=1)

        t_statistic = (
            sample_mean - 24
        ) / (sample_std / np.sqrt(sample_size))

        critical_value = stats.t.ppf(
            0.975,
            df=sample_size - 1
        )

        if abs(t_statistic) > critical_value:
            rejections += 1

    rejection_rate = rejections / 2000

    error_rate_results.append({
        "true_mean": true_mean,
        "sample_size": sample_size,
        "rejection_rate": rejection_rate
    })

error_rates_df = pd.DataFrame(error_rate_results)
error_rates_df.to_csv("outputs/error_rates.csv", index=False)

print("\nType I Error and Power:")
print(error_rates_df)
