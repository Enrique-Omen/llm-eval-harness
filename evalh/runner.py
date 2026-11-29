"""Load eval suites, run them through a provider, compute metrics."""
import statistics
from pathlib import Path

import yaml

from .checks import CHECKS, run_check


def load_suites(path):
    files = sorted(Path(path).glob("*.yaml")) if Path(path).is_dir() else [Path(path)]
    suites = []
    for f in files:
        doc = yaml.safe_load(f.read_text())
        for case in doc["cases"]:
            case["checks"] = doc.get("checks", []) + case.get("checks", [])
            if not case["checks"]:
                raise ValueError(f"{f.name}/{case['id']}: no checks")
            for c in case["checks"]:
                if c["type"] not in CHECKS:
                    raise ValueError(f"{f.name}/{case['id']}: unknown check {c['type']!r}")
        suites.append({"name": f.stem, "system": doc.get("system", ""), "cases": doc["cases"]})
    return suites


def run_case(suite, case, provider):
    result = {"suite": suite["name"], "id": case["id"], "error": None, "output": None,
              "latency_ms": None, "input_tokens": None, "output_tokens": None, "checks": []}
    try:
        r = provider.complete(suite["system"], case["input"])
    except Exception as e:  # a failed call is a failed case, not a crashed run
        result["error"] = f"{type(e).__name__}: {e}"
        result["checks"] = [{"type": c["type"], "passed": False, "detail": "no response"} for c in case["checks"]]
        result["passed"] = False
        return result
    result.update(output=r.text, latency_ms=round(r.latency_ms, 1),
                  input_tokens=r.input_tokens, output_tokens=r.output_tokens)
    for c in case["checks"]:
        try:
            ok, detail = run_check(c, r.text, case, provider.complete)
        except Exception as e:
            ok, detail = False, f"{type(e).__name__}: {e}"
        result["checks"].append({"type": c["type"], "passed": ok, "detail": detail})
    result["passed"] = all(c["passed"] for c in result["checks"])
    return result


def _total(results, key):
    vals = [r[key] for r in results if r[key] is not None]
    return sum(vals) if vals else None


def metrics(results):
    by_check = {}
    for r in results:
        for c in r["checks"]:
            m = by_check.setdefault(c["type"], {"passed": 0, "total": 0})
            m["passed"] += c["passed"]
            m["total"] += 1
    for m in by_check.values():
        m["pass_rate"] = round(m["passed"] / m["total"], 3)
    lat = sorted(r["latency_ms"] for r in results if r["latency_ms"] is not None)
    passed = sum(r["passed"] for r in results)
    return {
        "cases": len(results), "passed": passed,
        "pass_rate": round(passed / len(results), 3) if results else 0,
        "by_check": by_check,
        "latency_ms": {"mean": round(statistics.mean(lat), 1), "p95": lat[int(0.95 * (len(lat) - 1))]} if lat else None,
        "input_tokens": _total(results, "input_tokens"),
        "output_tokens": _total(results, "output_tokens"),
    }


def run(path, provider):
    results = [run_case(s, c, provider) for s in load_suites(path) for c in s["cases"]]
    return {"results": results, "metrics": metrics(results)}
