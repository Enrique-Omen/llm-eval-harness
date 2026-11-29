import json

import pytest

from evalh.providers import Recorder, Replay, Response
from evalh.runner import load_suites, run

SUITE = """
system: be brief
checks:
  - type: contains
    value: ok
cases:
  - id: one
    input: first
  - id: two
    input: second
    checks:
      - {type: regex, pattern: '^ok$'}
"""


class Fake:
    def complete(self, system, user):
        return Response("ok" if user == "first" else "ok!", 10.0, 5, 2)


@pytest.fixture
def suite_dir(tmp_path):
    (tmp_path / "s.yaml").write_text(SUITE)
    return tmp_path


def test_suite_checks_are_added_to_each_case(suite_dir):
    cases = load_suites(suite_dir)[0]["cases"]
    assert [len(c["checks"]) for c in cases] == [1, 2]


def test_unknown_check_and_empty_checks_are_rejected(tmp_path):
    f = tmp_path / "bad.yaml"
    f.write_text("cases:\n  - {id: a, input: x, checks: [{type: nope}]}\n")
    with pytest.raises(ValueError, match="unknown check"):
        load_suites(f)
    f.write_text("cases:\n  - {id: a, input: x}\n")
    with pytest.raises(ValueError, match="no checks"):
        load_suites(f)


def test_run_metrics(suite_dir):
    m = run(suite_dir, Fake())["metrics"]
    assert (m["cases"], m["passed"]) == (2, 1)
    assert m["by_check"]["contains"]["pass_rate"] == 1.0
    assert m["by_check"]["regex"] == {"passed": 0, "total": 1, "pass_rate": 0.0}
    assert (m["input_tokens"], m["output_tokens"]) == (10, 4)
    assert m["latency_ms"]["mean"] == 10.0


def test_record_then_replay_gives_same_results_without_the_provider(suite_dir, tmp_path):
    cassette = tmp_path / "c.json"
    rec = Recorder(Fake(), cassette)
    live = run(suite_dir, rec)
    rec.save()
    assert json.loads(cassette.read_text())
    assert run(suite_dir, Replay(cassette)) == live


def test_missing_cassette_entry_fails_the_case_not_the_run(suite_dir, tmp_path):
    cassette = tmp_path / "c.json"
    cassette.write_text("{}")
    result = run(suite_dir, Replay(cassette))
    assert result["metrics"]["passed"] == 0
    assert "re-record" in result["results"][0]["error"]


def test_shipped_example_runs_offline():
    result = run("evals", Replay("cassettes/replay.json"))
    assert result["metrics"]["cases"] == 9
    assert all(r["error"] is None for r in result["results"])
