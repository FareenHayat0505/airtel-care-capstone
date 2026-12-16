import pandas as pd

files = [
    "data/plans.csv",
    "data/clean/subscribers.csv",
    "data/agents.csv",
    "data/clean/tickets.csv",
    "data/clean/monthly_usage.csv"
]

for file in files:
    df = pd.read_csv(file)
    print(f"\n{file}")
    print(df.dtypes)
