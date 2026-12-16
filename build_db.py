import sqlite3
import pandas as pd
import csv
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"

DB_PATH = DATA_DIR / "care.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"

OUTPUT_DIR.mkdir(exist_ok=True)


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def clean_dataframe(df):
    df = df.astype(object)
    df = df.where(pd.notna(df), None)
    return df


def load_table(conn, table_name, file_path, columns):
    df = pd.read_csv(file_path, dtype={"phone": str})

    df = df[columns]

    if table_name == "subscribers":
        df["autopay"] = df["autopay"].map({"Yes": 1, "No": 0})

    df = clean_dataframe(df)

    column_names = ", ".join(columns)
    placeholders = ", ".join(["?"] * len(columns))

    query = f"""
        INSERT INTO {table_name} ({column_names})
        VALUES ({placeholders})
    """

    conn.executemany(query, df.values.tolist())


def build_database():
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = get_connection()

    with open(SCHEMA_PATH, "r", encoding="utf-8") as file:
        conn.executescript(file.read())


    load_table(
        conn,
        "plans",
        DATA_DIR / "plans.csv",
        ["plan_id", "plan_name", "line",
         "monthly_price_inr", "data_cap_gb"]
    )


    load_table(
        conn,
        "subscribers",
        DATA_DIR / "clean" / "subscribers.csv",
        ["subscriber_id", "name", "phone", "city",
         "plan_id", "contract", "tenure_months",
         "monthly_charges_inr", "support_calls_30d",
         "autopay", "signup_date", "cancellation_reason",
         "retention_offer_declined", "churned"]
    )


    load_table(
        conn,
        "agents",
        DATA_DIR / "agents.csv",
        ["agent_id", "agent_name", "city",
         "hours_before", "hours_after"]
    )


    load_table(
        conn,
        "tickets",
        DATA_DIR / "clean" / "tickets.csv",
        ["ticket_id", "subscriber_id", "created_at",
         "category", "channel", "priority", "city",
         "agent_id", "resolution_hours", "text"]
    )


    load_table(
        conn,
        "monthly_usage",
        DATA_DIR / "clean" / "monthly_usage.csv",
        ["subscriber_id", "month", "data_gb"]
    )

    conn.commit()

    tables = ["plans", "subscribers", "agents",
              "tickets", "monthly_usage"]

    counts = []

    for table in tables:
        count = conn.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]

        counts.append({"table": table, "rows": count})

    pd.DataFrame(counts).to_csv(
        OUTPUT_DIR / "db_counts.csv", index=False
    )

    return conn


def test_constraints(conn):
    results = []

    subscriber = conn.execute("""
        SELECT subscriber_id, name, phone, city, plan_id,
               contract, tenure_months, monthly_charges_inr,
               support_calls_30d, autopay, signup_date,
               cancellation_reason, retention_offer_declined, churned
        FROM subscribers
        WHERE subscriber_id = 'S0001'
    """).fetchone()

    subscriber_columns = [
        "subscriber_id", "name", "phone", "city", "plan_id",
        "contract", "tenure_months", "monthly_charges_inr",
        "support_calls_30d", "autopay", "signup_date",
        "cancellation_reason", "retention_offer_declined", "churned"
    ]

    def unique_phone():
        phone = "9999999999"
        while conn.execute(
            "SELECT 1 FROM subscribers WHERE phone = ?", (phone,)
        ).fetchone():
            phone = str(int(phone) - 1)
        return phone

    def test_insert(test_name, table, columns, values):
        query = f"""
            INSERT INTO {table} ({", ".join(columns)})
            VALUES ({", ".join(["?"] * len(values))})
        """

        conn.execute("SAVEPOINT constraint_test")

        try:
            conn.execute(query, values)
            results.append({
                "test": test_name,
                "raised": False,
                "message": "No error raised"
            })
        except sqlite3.IntegrityError as error:
            results.append({
                "test": test_name,
                "raised": True,
                "message": str(error)
            })
        finally:
            conn.execute("ROLLBACK TO constraint_test")
            conn.execute("RELEASE constraint_test")


    values = list(subscriber)
    values[0] = "TEST_FK_PLAN"
    values[2] = unique_phone()
    values[4] = "P99"

    test_insert("fk_unknown_plan", "subscribers",
                subscriber_columns, values)



    values = list(subscriber)
    values[2] = unique_phone()

    test_insert("pk_duplicate", "subscribers",
                subscriber_columns, values)


    values = list(subscriber)
    values[0] = "TEST_PHONE"

    test_insert("unique_phone", "subscribers",
                subscriber_columns, values)


    values = list(subscriber)
    values[0] = "TEST_NULL_NAME"
    values[1] = None
    values[2] = unique_phone()

    test_insert("not_null_name", "subscribers",
                subscriber_columns, values)


    ticket = list(conn.execute(
        "SELECT * FROM tickets LIMIT 1"
    ).fetchone())

    ticket[0] = "TEST_UNKNOWN_SUB"
    ticket[1] = "S9999"

    ticket_columns = [
        "ticket_id", "subscriber_id", "created_at",
        "category", "channel", "priority", "city",
        "agent_id", "resolution_hours", "text"
    ]

    test_insert("fk_unknown_subscriber", "tickets",
                ticket_columns, ticket)

    conn.execute("SAVEPOINT defaults_test")

    default_columns = [
        "subscriber_id", "name", "phone", "city",
        "plan_id", "contract", "tenure_months",
        "monthly_charges_inr", "autopay", "signup_date",
        "cancellation_reason", "retention_offer_declined",
        "churned"
    ]

    default_values = (
        "TEST_DEFAULTS",
        subscriber[1],
        unique_phone(),
        subscriber[3],
        subscriber[4],
        subscriber[5],
        subscriber[6],
        subscriber[7],
        subscriber[9],
        subscriber[10],
        subscriber[11],
        subscriber[12],
        subscriber[13]
    )

    conn.execute(
        f"""
        INSERT INTO subscribers ({", ".join(default_columns)})
        VALUES ({", ".join(["?"] * len(default_values))})
        """,
        default_values
    )

    defaults = conn.execute("""
        SELECT country, support_calls_30d
        FROM subscribers
        WHERE subscriber_id = 'TEST_DEFAULTS'
    """).fetchone()

    results.append({
        "test": "defaults",
        "raised": False,
        "message": f"country={defaults[0]};support_calls_30d={defaults[1]}"
    })

    conn.execute("ROLLBACK TO defaults_test")
    conn.execute("RELEASE defaults_test")

    pd.DataFrame(results).to_csv(
        OUTPUT_DIR / "constraint_tests.csv", index=False
    )

if __name__ == "__main__":
    connection = build_database()
    test_constraints(connection)
    connection.close()

    print("Database created successfully.")
    print("Table counts and constraint tests saved in outputs/.")
