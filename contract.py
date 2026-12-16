import json


CONTRACT = {
    "reasoning": {
        "type": "string",
        "description": "One sentence explaining the classification"
    },
    "customer_name": {
        "type": ["string", "null"]
    },
    "product": {
        "type": ["string", "null"]
    },
    "issue_type": {
        "type": "string",
        "allowed": ["billing", "technical", "cancellation", "other"]
    },
    "urgency": {
        "type": "string",
        "allowed": ["urgent", "normal", "low"]
    },
    "refund_requested": {
        "type": "boolean"
    },
    "amount_inr": {
        "type": ["number", "null"]
    }
}


def clean_for_prompt(text):
    return " ".join(text.replace("!", "").split())


def build_prompt(text, feedback=""):
    contract_text = json.dumps(CONTRACT, indent=4)

    prompt = (
        "Write only valid JSON following this contract.\n"
        f"CONTRACT:\n{contract_text}\n"
    )

    if feedback:
        prompt += f"{feedback}\n"

    prompt += f"MESSAGE: {clean_for_prompt(text)}"

    return prompt


def parse(raw):
    result = json.loads(raw)

    if not isinstance(result, dict):
        raise ValueError("Response must be a JSON object")

    return result


def check(result):
    problems = []

    for key, rules in CONTRACT.items():

        if key not in result:
            problems.append(f"Missing key: {key}")
            continue

        value = result[key]
        expected = rules["type"]

        if expected == "string":
            valid = isinstance(value, str)

        elif expected == "boolean":
            valid = isinstance(value, bool)

        elif expected == ["string", "null"]:
            valid = value is None or isinstance(value, str)

        elif expected == ["number", "null"]:
            valid = (
                value is None
                or (
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                )
            )

        else:
            valid = False

        if not valid:
            problems.append(f"Invalid type for {key}")
            continue

        if "allowed" in rules and value not in rules["allowed"]:
            problems.append(f"Invalid value for {key}: {value}")

    return problems
