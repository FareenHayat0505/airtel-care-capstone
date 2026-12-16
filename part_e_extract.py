import json
from pathlib import Path

import pandas as pd

from contract import build_prompt, clean_for_prompt, parse, check
from mock_llm import mock_extract


ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"


def extract(ticket_id, text, max_attempts):
    feedback = ""
    total_prompt_chars = 0
    last_failure = ""

    for attempt in range(1, max_attempts + 1):
        prompt = build_prompt(text, feedback)
        total_prompt_chars += len(prompt)

        raw = mock_extract(prompt, ticket_id, attempt)

        try:
            result = parse(raw)
        except (ValueError, json.JSONDecodeError) as error:
            last_failure = f"parse: {error}"
            feedback = (
                "Your previous response was invalid: "
                f"JSON parsing failed: {error}"
            )
            continue

        problems = check(result)

        if problems:
            last_failure = "validation: " + "; ".join(problems)
            feedback = (
                "Your previous response was invalid: "
                + "; ".join(problems)
            )
            continue

        return {
            "status": "accepted",
            "attempts": attempt,
            "failure_reason": "",
            "result": result,
            "prompt_chars": total_prompt_chars
        }

    return {
        "status": "rejected",
        "attempts": max_attempts,
        "failure_reason": last_failure,
        "result": None,
        "prompt_chars": total_prompt_chars
    }


def main():
    OUTPUTS.mkdir(exist_ok=True)

    tickets = pd.read_csv(ROOT / "data" / "clean" / "tickets.csv")
    tickets = tickets.sort_values("ticket_id").head(300).copy()

    tradeoff_rows = []
    extraction_rows = []

    for max_attempts in (1, 2, 3):
        accepted = 0
        rejected = 0
        total_attempts = 0
        total_prompt_chars = 0

        for row in tickets.itertuples(index=False):
            outcome = extract(
                row.ticket_id,
                row.text,
                max_attempts
            )

            total_attempts += outcome["attempts"]
            total_prompt_chars += outcome["prompt_chars"]

            if outcome["status"] == "accepted":
                accepted += 1
            else:
                rejected += 1

            if max_attempts == 2:
                result = outcome["result"]

                extraction_rows.append({
                    "ticket_id": row.ticket_id,
                    "status": outcome["status"],
                    "attempts": outcome["attempts"],
                    "failure_reason": outcome["failure_reason"],
                    "issue_type": result["issue_type"] if result else "",
                    "urgency": result["urgency"] if result else ""
                })

        tradeoff_rows.append({
            "max_attempts": max_attempts,
            "accepted": accepted,
            "rejected": rejected,
            "mean_attempts": total_attempts / len(tickets),
            "prompt_chars": total_prompt_chars
        })

    pd.DataFrame(tradeoff_rows).to_csv(
        OUTPUTS / "extraction_tradeoff.csv",
        index=False
    )

    pd.DataFrame(extraction_rows).to_csv(
        OUTPUTS / "extraction_results.csv",
        index=False
    )

    chars_before = sum(len(str(text)) for text in tickets["text"])
    chars_after = sum(
        len(clean_for_prompt(str(text)))
        for text in tickets["text"]
    )

    reduction_pct = (
        (chars_before - chars_after) / chars_before * 100
    )

    with open(OUTPUTS / "prompt_cleaning.json", "w") as file:
        json.dump({
            "chars_before": chars_before,
            "chars_after": chars_after,
            "reduction_pct": round(reduction_pct, 2)
        }, file, indent=4)

    results = pd.read_csv(OUTPUTS / "extraction_results.csv")
    accepted_results = results[results["status"] == "accepted"]

    category_mapping = {
        "billing": "billing",
        "router": "technical",
        "roaming": "technical",
        "sim": "technical",
        "cancellation": "cancellation",
        "other": "other"
    }

    ticket_categories = tickets.set_index("ticket_id")["category"]

    agreements = 0

    for row in accepted_results.itertuples(index=False):
        expected = category_mapping.get(
            str(ticket_categories[row.ticket_id]).lower(),
            "other"
        )

        if row.issue_type == expected:
            agreements += 1

    issue_type_agreement = (
        agreements / len(accepted_results)
        if len(accepted_results) else 0
    )

    with open(OUTPUTS / "extraction_quality.json", "w") as file:
        json.dump({
            "accepted": len(accepted_results),
            "issue_type_agreement": round(issue_type_agreement, 4)
        }, file, indent=4)

    print("Extraction experiments completed.")
    print(pd.DataFrame(tradeoff_rows).to_string(index=False))
    print("Prompt cleaning:", chars_before, chars_after, round(reduction_pct, 2))
    print("Extraction quality:", len(accepted_results), round(issue_type_agreement, 4))


if __name__ == "__main__":
    main()
