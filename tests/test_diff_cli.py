import json

from evalh.cli import main
from evalh.report import diff_runs


def mk(**passed):
    results = [{"suite": "s", "id": k, "passed": v} for k, v in passed.items()]
    return {"results": results, "metrics": {"passed": sum(passed.values()), "cases": len(passed)}}


def test_diff_flags_regression():
    text, bad = diff_runs(mk(a=True, b=True), mk(a=True, b=False))
    assert bad and "s/b" in text and "REGRESSED" in text


def test_diff_fix_and_new_case_are_not_regressions():
    text, bad = diff_runs(mk(a=False), mk(a=True, c=False))
    assert not bad and "fixed" in text and "new cases" in text


def test_vanished_case_counts_as_regression():
    text, bad = diff_runs(mk(a=True, b=True), mk(a=True))
    assert bad and "MISSING" in text


def test_cli_run_and_diff_exit_codes(tmp_path, capsys):
    run_json = tmp_path / "run.json"
    assert main(["run", "evals", "--cassette", "cassettes/replay.json", "--out", str(run_json)]) == 0
    assert main(["diff", "results/baseline.json", str(run_json)]) == 0

    worse = json.loads(run_json.read_text())
    worse["results"][0]["passed"] = False
    worse_json = tmp_path / "worse.json"
    worse_json.write_text(json.dumps(worse))
    assert main(["diff", "results/baseline.json", str(worse_json)]) == 1
    assert "REGRESSED" in capsys.readouterr().out
