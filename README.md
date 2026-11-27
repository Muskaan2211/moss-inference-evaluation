# Moss Inference & Tasks API evaluation

A Python evaluation harness for Moss's inference, retrieval and browser task APIs. Live tests were run on November 26, 2026 (Arizona time), using synthetic data and public read-only websites. This is a small exploratory evaluation, not a production load test.

## Results

### Inference (`moss/fastlane-1`)

| Metric | Observed |
|---|---:|
| Non-streaming exact-answer success | 7/7 |
| Streaming exact-answer success | 7/7 |
| Non-streaming median / P95 (nearest rank) | 179.55 / 738.80 ms |
| Streaming median / P95 (nearest rank) | 288.21 / 514.59 ms |
| Median time to first nonempty text delta | 285.15 ms |

The model returned `MOSS-CHECK` in both modes and retained `ORCHID-731` when the conversation history was supplied. Invalid models returned HTTP 400 `model_not_found`; the Responses API rejected `previous_response_id` with HTTP 400 `unsupported_parameter` and instructed the caller to send the conversation history. These are expected validation responses, not service failures.

### Controlled retrieval

The initial runs used the onboarding sample index, which did not contain the fictional test facts. The final run used `moss-evaluation-context`, created from `data/cedar-faq.txt` with `moss-minilm`.

| Question | Retrieval off | Retrieval on | Reported retrieval time (on) |
|---|---|---|---:|
| Cedar headphones return window | UNKNOWN | 17 days | 773.2 ms |
| Support ticket prefix | UNKNOWN | ZQ-81 | 12.7 ms |
| Warranty period (absent from source) | UNKNOWN | UNKNOWN | 12.5 ms |

Against the reference answers, 1/3 matched without retrieval and 3/3 with retrieval. The two answerable questions were both recovered; the unanswerable question was correctly declined in both modes. Retrieval added 304 prompt tokens per question in these three pairs. The first retrieval on the sample index was also slow (1,013.3 ms), while later calls were around 12 ms. This is consistent with possible initialization overhead, but the cause has not been isolated. A larger dataset and repeated cold/warm trials would be necessary to generalize.

### Tasks (`moss-fast`, low effort)

| Scenario | Terminal outcome | Server execution time | Reported total cost |
|---|---|---:|---:|
| Exact heading extraction | Completed; schema passed | 20.81 s | $0.005313 |
| Unreachable `.invalid` URL | Completed; reported navigation failure | 19.86 s | $0.005541 |
| Navigation with $0.01 limit | Completed; reported following IANA link | 23.77 s | $0.006782 |
| Immediate cancellation | Cancelled; zero model calls | 2.75 s | $0.000333 |

Total reported browser-task cost: $0.017969 (not total project spend). Invalid environment returned HTTP 400. Identical idempotency-key replay returned the same task ID and replay flag; a modified request using that key returned HTTP 422 `idempotency_key_reused`.

## Product observations and improvement ideas

- **Portal:** Guided onboarding creates a 100-document sample index, provides Python-specific snippets, and exposes relevance scores and browser search latency. The model catalog displays input, cached-input and output prices separately. The observed usage screen showed accumulated charges but did not prominently display remaining signup credits. A clearer distinction between local retrieval timing and end-to-end inference timing, plus a visible remaining-credit indicator, would help.
- **Inference:** Descriptive errors and streaming support make integration straightforward. Explicit conversation-state support (or clearer guidance on stateless history management) and cold/warm retrieval timing breakdowns would improve integration and diagnosis.
- **Tasks:** Idempotency, structured output and cost breakdowns are useful. A completed task can truthfully report a failed navigation: the unreachable URL returned `ERR_SOCKS_CONNECTION_FAILED` in output text, with `error: null`. A separate machine-readable navigation outcome would help downstream automation. The basic task returned `Example Domain` as a heading while the navigation task reported no visible heading element; this discrepancy warrants DOM-level evidence, not a claim that either response is definitively wrong. Schema compliance alone does not establish factual accuracy. The basic extraction required five model calls and 25,857 input tokens; a deterministic extraction path may reduce overhead. Progress counters stayed at zero across several polls. Cancellation was asynchronous and still incurred a small browser charge.

## Reproduce

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Register at https://portal.usemoss.dev/inference. Set your own `MOSS_PROJECT_ID` and `MOSS_PROJECT_KEY` locally in `.env`, and use `MOSS_MODEL=moss/fastlane-1`. Never publish credentials. For the initial sample-index run set `MOSS_INDEX=product-search-context`; for the controlled run upload `data/cedar-faq.txt` as `moss-evaluation-context` and update `MOSS_INDEX` accordingly.

```bash
python -m unittest discover -s tests -v
python evaluate.py inference --repeats 1
python evaluate.py inference --repeats 5
python evaluate.py tasks invalid
python evaluate.py tasks basic
python evaluate.py tasks failure
python evaluate.py tasks budget
python evaluate.py tasks cancel
# Switch MOSS_INDEX to the custom index in .env before the next command
python evaluate.py inference --repeats 1
python evaluate.py summary
```

Run individually and check credits. Browser/traffic charges may be additional to model-call limits. Do not blindly resubmit after network errors. The low-budget task stayed within its configured limit, but this does not demonstrate behavior at actual budget exhaustion.

## Evidence and limitations

- `evaluate.py`: request harness, streaming parser, task lifecycle polling and summary generation.
- `tests/`: three local helper tests, all passed in the local run.
- `results/run-*.jsonl`: live request/response logs, timings and task snapshots.
- `results/summary.json`: aggregate benchmark metrics and terminal task outcomes.
- `data/cedar-faq.txt`: synthetic ground truth.

Only seven samples per inference mode and three retrieval questions were tested. P95 is nearest rank, which equals the maximum in these samples. Client-observed latency includes network and parsing overhead. The task file endpoint listed screenshots; their contents and raw traces were not independently inspected. The navigation outcome was agent-reported, not independently verified. The test logs should be reviewed for private content, account identifiers, signed links and credentials before publication. The evaluation harness and documentation were developed with AI assistance; the live runs were executed locally against Moss.

## API references

- https://docs.moss.dev/docs/inference/openai-compatibility
- https://docs.moss.dev/docs/inference/retrieval
- https://docs.moss.dev/docs/api-reference/v1/inference/tasks
