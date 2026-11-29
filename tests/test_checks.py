import pytest

from evalh.checks import run_check
from evalh.providers import Response

SCHEMA = {"type": "object", "required": ["a"], "properties": {"a": {"type": "integer"}}}


def check(c, output, case=None, judge=None):
    return run_check(c, output, case or {"input": "q"}, judge)[0]


def test_exact_string_ignores_surrounding_whitespace():
    assert check({"type": "exact"}, " hi\n", {"input": "q", "expected": "hi"})
    assert not check({"type": "exact"}, "ho", {"input": "q", "expected": "hi"})


def test_exact_json_ignores_formatting_and_key_order():
    case = {"input": "q", "expected": {"a": 1, "b": 2}}
    assert check({"type": "exact"}, '{"b": 2,\n "a": 1}', case)
    assert not check({"type": "exact"}, '{"a": 1}', case)
    assert not check({"type": "exact"}, "not json", case)


def test_exact_without_expected_is_an_error():
    with pytest.raises(ValueError):
        check({"type": "exact"}, "x")


def test_contains_and_regex():
    assert check({"type": "contains", "value": "refund"}, "A refund was issued")
    assert not check({"type": "contains", "value": "refund"}, "nothing")
    assert check({"type": "regex", "pattern": r"A-\d{5}"}, "order A-10293")
    assert not check({"type": "regex", "pattern": r"A-\d{5}"}, "order A-1")


def test_json_schema():
    c = {"type": "json_schema", "schema": SCHEMA}
    assert check(c, '{"a": 1}')
    assert not check(c, '{"a": "x"}')
    assert not check(c, "```json\n{}\n```")


@pytest.mark.parametrize("verdict,expected", [("PASS\nlooks right", True), ("FAIL\nwrong", False), ("", False)])
def test_llm_judge_reads_first_word_of_verdict(verdict, expected):
    seen = {}

    def judge(system, user):
        seen["user"] = user
        return Response(verdict, 1.0)

    c = {"type": "llm_judge", "rubric": "be nice"}
    assert check(c, "out", {"input": "in"}, judge) is expected
    assert "be nice" in seen["user"] and "out" in seen["user"] and "in" in seen["user"]
