SCHEMA = {
    "subscriber_id": {"type": "str", "required": True},

    "plan_id": {
        "type": "str",
        "required": True,
        "allowed": ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"]
    },

    "contract": {
        "type": "str",
        "required": True,
        "allowed": ["month-to-month", "one-year", "two-year"]
    },

    "tenure_months": {
        "type": "int",
        "required": True,
        "min": 1,
        "max": 72
    },

    "monthly_charges_inr": {
        "type": "float",
        "required": True,
        "min": 1,
        "max": 3000
    },

    "support_calls_30d": {
        "type": "int",
        "required": True,
        "min": 0,
        "max": 20
    },

    "autopay": {
        "type": "str",
        "required": True,
        "allowed": ["Yes", "No"]
    }
}
def is_missing(value):
    return str(value).strip().lower() in ["", "na", "null", "none"]
def safe_int(value):
    try:
        return int(value)
    except (ValueError, TypeError):
        return None
def safe_float(value):
    try:
        return float(value)
    except (ValueError, TypeError):
        return None
def validate_record(record, schema):

    violations = []

    for field, rules in schema.items():

        value = record.get(field)
        if rules.get("required") and is_missing(value):
            violations.append((field, "required"))
            continue
        expected_type = rules.get("type")

        if expected_type == "int":
            converted = safe_int(value)

        elif expected_type == "float":
            converted = safe_float(value)

        else:
            converted = value

        if converted is None:
            violations.append((field, "type"))
            continue
        if "min" in rules and converted < rules["min"]:
            violations.append((field, "min"))

        if "max" in rules and converted > rules["max"]:
            violations.append((field, "max"))

        if "allowed" in rules and value not in rules["allowed"]:
            violations.append((field, "allowed"))
    return violations

test_record = {
    "subscriber_id": "S1001",
    "plan_id": "P99",
    "contract": "One-Year",
    "tenure_months": "80",
    "monthly_charges_inr": "999",
    "support_calls_30d": "5",
    "autopay": "Yes"
}

print(validate_record(test_record, SCHEMA))
import pandas as pd

raw_df = pd.read_csv(
    "data/raw_subscribers.csv",
    dtype=str,
    keep_default_na=False
)

print(raw_df.shape)
raw_violations = []

for _, row in raw_df.iterrows():
    record = row.to_dict()
    violations = validate_record(record, SCHEMA)

    raw_violations.append(violations)

print("Total records checked:", len(raw_violations))
print("Records with violations:", sum(bool(v) for v in raw_violations))
from collections import Counter

violation_counts = Counter()

for violations in raw_violations:
    violation_counts.update(violations)

for (field, rule), count in sorted(violation_counts.items()):
    print(field, rule, count)
report = []

for (field, rule), count in sorted(violation_counts.items()):
    report.append({
        "stage": "raw",
        "field": field,
        "rule": rule,
        "violations": count
    })

report.append({
    "stage": "raw",
    "field": "ALL",
    "rule": "rows_with_any_violation",
    "violations": sum(bool(v) for v in raw_violations)
})

report_df = pd.DataFrame(report)

report_df.to_csv("outputs/validation_report.csv", index=False)

print(report_df)
# Validate cleaned subscribers
clean_df = pd.read_csv(
    "data/clean/subscribers.csv",
    dtype=str,
    keep_default_na=False
)

clean_violations = []

for _, row in clean_df.iterrows():
    record = row.to_dict()
    violations = validate_record(record, SCHEMA)
    clean_violations.append(violations)

print("\n--- CLEAN VALIDATION ---")
print("Total records checked:", len(clean_violations))
print("Records with violations:", sum(bool(v) for v in clean_violations))

# Count clean-stage violations
clean_violation_counts = Counter()

for violations in clean_violations:
    clean_violation_counts.update(violations)

# Append clean violations to existing report
for (field, rule), count in sorted(clean_violation_counts.items()):
    report.append({
        "stage": "clean",
        "field": field,
        "rule": rule,
        "violations": count
    })

report.append({
    "stage": "clean",
    "field": "ALL",
    "rule": "rows_with_any_violation",
    "violations": sum(bool(v) for v in clean_violations)
})

# Save combined report
report_df = pd.DataFrame(report)
report_df.to_csv("outputs/validation_report.csv", index=False)

print("\nUpdated validation report:")
print(report_df)
