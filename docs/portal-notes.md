# Moss Portal Evaluation

## Onboarding

- Guided onboarding with Python and TypeScript SDK options.
- Automatically created a sample index containing 100 documents.
- Displayed an initial browser-based retrieval latency of 1.0 ms.
- Provided integration examples directly within the portal.

## Developer Experience

- Project credentials were accessible through Configure and API Keys.
- The model catalog displayed model identifiers and input,
  cached-input, and output token pricing.
- Separate sections for indexes, tasks, analytics, logs, and traces
  made the dashboard easy to navigate.
- Successfully uploaded a custom text dataset and created an index
  using the default moss-minilm embedding model.

## Areas for Improvement

- Display remaining signup credits alongside accumulated usage costs.
- Explain how retrieval relevance scores are calculated.
- Distinguish browser-based retrieval latency from end-to-end
  inference latency more explicitly.
- Surface cold and warm retrieval measurements separately.
- Provide more granular task progress indicators.

## Proposed Improvements

- Add a prominent credit balance indicator.
- Add explanatory tooltips for retrieval scores and latency metrics.
- Improve task progress visibility with execution stages.
- Provide clearer links between tasks, traces, and usage metrics.

## Usage Observations

- Initial accumulated project cost displayed: $0.01.
- Four browser tasks reported a combined cost of $0.017969.
- Remaining signup credit balance was not verified.

## Limitations

Observations are based on a single account and a small evaluation
dataset. The reported latency measurements are exploratory and
should not be interpreted as production-scale benchmarks.
