"""Console report and run-to-run diff."""


def _key(r):
    return f"{r['suite']}/{r['id']}"


def format_report(run):
    rows = [(_key(r), "PASS" if r["passed"] else "FAIL",
             ",".join(c["type"] for c in r["checks"] if not c["passed"]) or "-",
             f"{r['latency_ms']:.0f}ms" if r["latency_ms"] is not None else "-")
            for r in run["results"]]
    w = max((len(r[0]) for r in rows), default=4)
    lines = [f"{'case'.ljust(w)}  result  {'failed checks':<26}  latency"]
    lines += [f"{k.ljust(w)}  {s:<6}  {f:<26}  {lat}" for k, s, f, lat in rows]
    m = run["metrics"]
    lines.append("")
    lines.append(f"passed {m['passed']}/{m['cases']} ({m['pass_rate']:.0%})")
    for name, c in m["by_check"].items():
        lines.append(f"  {name:<12} {c['passed']}/{c['total']} ({c['pass_rate']:.0%})")
    if m["latency_ms"]:
        lines.append(f"latency mean {m['latency_ms']['mean']}ms, p95 {m['latency_ms']['p95']}ms")
    if m["input_tokens"] is not None:
        lines.append(f"tokens in {m['input_tokens']}, out {m['output_tokens']}")
    return "\n".join(lines)


def diff_runs(baseline, run):
    """Return (text, has_regression). A case that vanished counts as a regression."""
    old = {_key(r): r["passed"] for r in baseline["results"]}
    new = {_key(r): r["passed"] for r in run["results"]}
    regressed = [k for k in old if old[k] and new.get(k) is False]
    missing = [k for k in old if k not in new]
    fixed = [k for k in old if not old[k] and new.get(k)]
    added = [k for k in new if k not in old]
    lines = [f"baseline {baseline['metrics']['passed']}/{baseline['metrics']['cases']}"
             f" -> run {run['metrics']['passed']}/{run['metrics']['cases']}"]
    for title, keys, mark in [("REGRESSED (passed -> failed)", regressed, "-"),
                              ("MISSING from run", missing, "-"),
                              ("fixed (failed -> passed)", fixed, "+"),
                              ("new cases", added, "+")]:
        if keys:
            lines.append(f"{title}:")
            lines += [f"  {mark} {k}" for k in keys]
    if not (regressed or missing):
        lines.append("no regressions")
    return "\n".join(lines), bool(regressed or missing)
