"""Check implementations. Each returns (passed, detail)."""
import json
import re

import jsonschema

JUDGE_SYSTEM = (
    "You are a strict grader. Reply with PASS or FAIL on the first line, "
    "then one short sentence explaining why."
)


def _exact(check, output, case, judge):
    expected = case.get("expected")
    if expected is None:
        raise ValueError("exact check needs `expected` on the case")
    if isinstance(expected, str):
        return output.strip() == expected.strip(), "string compare"
    try:
        return json.loads(output) == expected, "json compare"
    except json.JSONDecodeError as e:
        return False, f"output is not JSON: {e.msg}"


def _contains(check, output, case, judge):
    return check["value"] in output, f"contains {check['value']!r}"


def _regex(check, output, case, judge):
    return re.search(check["pattern"], output) is not None, f"regex {check['pattern']!r}"


def _json_schema(check, output, case, judge):
    try:
        jsonschema.validate(json.loads(output), check["schema"])
    except json.JSONDecodeError as e:
        return False, f"output is not JSON: {e.msg}"
    except jsonschema.ValidationError as e:
        return False, f"schema: {e.message}"
    return True, "schema ok"


def _llm_judge(check, output, case, judge):
    prompt = f"Rubric: {check['rubric']}\n\nInput:\n{case['input']}\n\nOutput:\n{output}"
    verdict = judge(JUDGE_SYSTEM, prompt).text.strip()
    return verdict.upper().startswith("PASS"), verdict.splitlines()[0] if verdict else "empty verdict"


CHECKS = {
    "exact": _exact,
    "contains": _contains,
    "regex": _regex,
    "json_schema": _json_schema,
    "llm_judge": _llm_judge,
}


def run_check(check, output, case, judge):
    return CHECKS[check["type"]](check, output, case, judge)
