import argparse
import json
import sys
from pathlib import Path

from .providers import REAL, Recorder, Replay
from .report import diff_runs, format_report
from .runner import run


def _provider(args):
    if args.provider == "replay":
        return Replay(args.cassette)
    if not args.model:
        sys.exit(f"--model is required for provider {args.provider}")
    real = REAL[args.provider](args.model)
    return Recorder(real, args.cassette) if args.record else real


def cmd_run(args):
    provider = _provider(args)
    result = run(args.path, provider)
    if args.record:
        provider.save()
    print(format_report(result))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return 0


def cmd_diff(args):
    text, regressed = diff_runs(json.loads(Path(args.baseline).read_text()),
                                json.loads(Path(args.run).read_text()))
    print(text)
    return 1 if regressed else 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="evalh")
    sub = p.add_subparsers(required=True)

    r = sub.add_parser("run", help="run eval suites through a provider")
    r.add_argument("path", help="a YAML file or a directory of them")
    r.add_argument("--provider", choices=["replay", *REAL], default="replay")
    r.add_argument("--model", help="model name (real providers)")
    r.add_argument("--cassette", default="cassettes/replay.json")
    r.add_argument("--record", action="store_true", help="save real responses to the cassette")
    r.add_argument("--out", help="write full results as JSON")
    r.set_defaults(fn=cmd_run)

    d = sub.add_parser("diff", help="compare two result files; exit 1 on regression")
    d.add_argument("baseline")
    d.add_argument("run")
    d.set_defaults(fn=cmd_diff)

    args = p.parse_args(argv)
    if getattr(args, "record", False) and args.provider == "replay":
        p.error("--record needs a real provider")
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
