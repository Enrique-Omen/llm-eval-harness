# llm-eval-harness

A small CLI that runs a prompt or agent against a golden set of cases, scores each answer with simple checks, and exits non-zero when a new version breaks a case that used to pass.

Changing a prompt or swapping a model usually fixes one case and quietly breaks another. Every run is saved as JSON, and `evalh diff` compares two runs case by case, so the break shows up in CI instead of in production.

## Quickstart

Needs Python 3.11 or newer. No API keys: the replay provider reads recorded answers from `cassettes/`.

```bash
git clone https://github.com/Enrique-Omen/llm-eval-harness && cd llm-eval-harness
pip install -e ".[dev]"
python -m evalh run evals/ --provider replay --out results/run.json
python -m evalh diff results/baseline.json results/run.json   # exit 1 on regression
```

Output of the `run` step (the bundled set extracts fields from 9 support tickets):

```
case                         result  failed checks               latency
tickets/t01-double-charge    PASS    -                           662ms
...
tickets/t08-refund-missing   FAIL    exact                       413ms
tickets/t09-slow-search      FAIL    exact,json_schema,llm_judge 757ms

passed 7/9 (78%)
latency mean 668.6ms, p95 846.2ms
tokens in 1345, out 600
```

and of `diff`:

```
baseline 7/9 -> run 7/9
no regressions
```

When a later run breaks a case that passed in the baseline, `diff` lists it and exits 1. For example:

```
baseline 7/9 -> run 6/9
REGRESSED (passed -> failed):
  - tickets/t03-locked-out
```

**Status:** early (0.1.0). The bundled cassette is synthetic, generated with a stub provider, with two planted failures so the demo shows both passes and regressions. To use it for real, record your own cassette with `--record` and an API key (see below).

## Writing cases

```yaml
system: Extract a ticket as JSON.
checks:                     # applied to every case in the file
  - type: json_schema
    schema: {type: object, required: [category]}
cases:
  - id: t01
    input: "I was charged twice for order A-10293."
    expected: {category: billing}
    checks:                 # added for this case only
      - {type: exact}       # compares to `expected`
      - {type: regex, pattern: 'A-\d{5}'}
```

| check | passes when |
|---|---|
| `exact` | output equals `expected` (strings trimmed; objects compared as parsed JSON) |
| `contains` | output contains `value` |
| `regex` | `pattern` matches somewhere in the output |
| `json_schema` | output is JSON that validates against `schema` |
| `llm_judge` | the model, given your `rubric`, answers PASS (optional; costs one extra call) |

## Real providers and recording

```bash
export ANTHROPIC_API_KEY=...   # or GEMINI_API_KEY / OPENAI_API_KEY (--provider gemini / openai)
python -m evalh run evals/ --provider anthropic --model <model-name> --record
```

`--record` saves every response (including judge calls) to the cassette, so the next run can use `--provider replay`.

## Adding a provider

A provider is any object with `complete(system, user) -> Response`. In `evalh/providers.py`, write the class (see `Anthropic`, about 12 lines) and add it to the `REAL` dict. The CLI picks it up from there.

## Design decisions

- **Cassettes are keyed by a hash of (system prompt, input).** Edit a prompt and replay fails loudly for that case instead of serving a stale answer. Re-record when you change prompts on purpose.
- **A failed call is a failed case**, not a crashed run, so one timeout does not hide the other results.
- **The diff treats a vanished case as a regression.** Deleting a failing test should not turn the build green.
- **Temperature 0** on Anthropic and Gemini; the OpenAI provider leaves the API default, because reasoning models reject any other value. Real models still vary; for noisy suites, compare pass rates instead of single cases.
- **Few dependencies** (httpx, pyyaml, jsonschema). Providers use plain HTTP, no vendor SDKs.
- CI runs the replay eval and diffs it against the committed `results/baseline.json`. Update the baseline in the same commit as an intentional change.

## Tests

```bash
pytest -q
```

## License

MIT
