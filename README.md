# Agentic Incident Response

An LLM-based agent for investigating and diagnosing system incidents through iterative tool calling and retrieval. The agent uses MCP to access logs, service metrics, deployment information and troubleshooting runbooks, deciding which evidence to retrieve as the investigation progresses.

The project covers two incident investigation scenarios: a simulated API failure and failure classification on a real-world Hadoop log corpus from LogHub containing **over 35 million tokens**. Rather than processing the full logs, the agent selectively retrieves relevant evidence through iterative tool calls. The experiments evaluate retrieval, prompting and context management using Qwen3-8B and Qwen4-35B-A3B-FP8, with zero-shot and few-shot GPT-6.2 (XHigh reasoning) runs as external comparisons. The best agent configuration reaches **72.7% accuracy (40/55)**, up from 31.3% with literal substring search. GPT-6.2 reaches 61.8% with zero-shot prompting and 70.9% with few-shot prompting.

## How it works

The agent loop is implemented from scratch in Python, without an agent orchestration framework. It uses native tool calling to investigate incidents iteratively. Tool definitions are discovered through MCP and passed to the model using JSON Schema. Tool results are added to the conversation until the model returns a final answer. A persistent MCP session reuses the same server process throughout each run.

## Current tools

The Hadoop retrieval tool exposed through MCP depends on the evaluation version. The implementations are retained for comparison.

- `get_metrics()` — simulated latency, GPU utilization and queue length.
- `get_deployment()` — latest deployment and configuration changes.
- `get_logs(service, limit)` — simulated API, worker or database logs.
- `search_runbooks(query, top_k=3)` — embedding search over troubleshooting runbooks.
- `search_logs(application_id, query, limit=20, start_line=1)` — literal substring search, with source file and line numbers.
- `search_logs_bm25_v1(application_id, query, limit=20)` — BM25 over individual log lines.
- `search_logs_bm25_v2(application_id, query, limit, chunk_size=50, overlap=10)` — BM25 over log chunks with source files and line ranges; retrieval limits vary by version.
- `search_logs_dense(application_id, query, limit)` — BGE-M3 semantic search in Qdrant, filtered by application ID.
- `search_logs_hybrid(app, query, limit)` — BM25 and dense retrieval combined using reciprocal rank fusion (RRF).

## RAG

Runbook retrieval is exposed as an MCP tool rather than invoked automatically. Runbooks are chunked and embedded using SentenceTransformers; cosine similarity ranks the top-k chunks. Chunks and embeddings are cached in memory after the first retrieval.

## Hadoop logs

The agent searches application logs through MCP rather than receiving the full logs in context. The labeled LogHub Hadoop dataset covers Normal, Machine down, Network disconnection and Disk full. The smaller `Hadoop_2k` sample is used for development and debugging. Dense retrieval uses normalized 1024-dimensional BGE-M3 embeddings of 50-line chunks with 10-line overlap, stored in a persistent local Qdrant database and ranked by cosine similarity. Hybrid retrieval uses the same chunking for both methods, retrieves candidates from each method (five per method in v4; ten configured for v6), and combines their rankings using reciprocal rank fusion (k=60). Identical chunks are matched by source file and line range. If BM25 returns no matches, the dense ranking is used.

## Evaluation

Evaluation uses 55 labeled LogHub Hadoop applications (11 Normal, 28 Machine down, 7 Network disconnection, 9 Disk full). The first three versions use five runs each; subsequent versions and each external comparison use one run. Both Qwen models run via vLLM on RunPod at temperature 0.2: Qwen3-8B on an RTX 5090 (32 GB VRAM, 40,960-token context limit) and Qwen4-35B-A3B-FP8 on a 96 GB GPU (1,048,576-token context limit). The Qwen4 experiments retain the same agent architecture, retrieval implementations and core few-shot prompt structure, with larger context and output budgets and adjusted retrieval limits. Neither model is fine-tuned.

### Evaluation versions

- **v1:** Case-insensitive literal substring search.
- **v2.1:** BM25 over individual log lines.
- **v2.2:** BM25 over 50-line chunks, at most five chunks per search. Older tool responses are shortened in model context but retained locally; output limit: 6,000 tokens.
- **v2.3:** v2.2 with few-shot prompting.
- **v2.4:** v2.3 with revised context management.
- **v3:** BGE-M3 dense retrieval with Qdrant, few-shot prompting and context management.
- **v4:** Hybrid retrieval (BM25 + BGE-M3 dense retrieval, RRF), few-shot prompting and context management.
- **v5:** Qwen4 with BM25, few-shot prompting, 50-line chunks, 10-line overlap, 1,015,808 input and 32,768 output tokens, and up to 10 agent iterations.
- **v5.1:** v5 with an expanded diagnostic prompt, increased retrieval limits, up to 20 agent iterations and reasoning fallback.
- **v5.2:** Return to the shorter v5 prompt, with default retrieval limit 5 and configured cap 10.
- **v6:** Qwen4 hybrid RRF with the v5.2 prompt adapted only to describe hybrid retrieval; ten candidates per method, default return limit 5, cap 10.
- **GPT-6.2 (zero-shot):** XHigh reasoning with the full log corpus uploaded, a general diagnostic prompt and unrestricted local analysis within available resources.
- **GPT-6.2 (few-shot):** Same setup, using a prompt adapted from v5.2 with the same four examples and core diagnostic instructions. Both external runs prohibit internet access and prior conversation context.

### Overall results

| Version | Runs | Accuracy | Macro F1 | Weighted F1 |
| --- | ---: | ---: | ---: | ---: |
| v1 | 5 | 31.3% | 0.346 | 0.256 |
| v2.1 | 5 | 30.2% | 0.333 | 0.257 |
| v2.2 | 5 | 28.7% | 0.329 | 0.216 |
| v2.3 | 5 | 58.2% | 0.570 | 0.598 |
| v2.4 | 1 | 61.8% | 0.616 | 0.622 |
| v3 | 1 | 43.6% | 0.465 | 0.426 |
| v4 | 1 | 50.9% | 0.498 | 0.533 |
| v5 | 1 | 70.9% | 0.692 | 0.726 |
| v5.1 | 1 | 65.5% | 0.656 | 0.677 |
| v5.2 | 1 | **72.7%** | **0.717** | **0.747** |
| v6 | 1 | 70.9% | 0.693 | 0.722 |
| GPT-6.2 Sol zero-shot (XHigh) - Native GPT Harness | 1 | 61.8% | 0.613 | 0.630 |
| GPT-6.2 Sol few-shot (XHigh) - Native GPT Harness | 1 | 70.9% | 0.695 | 0.726 |

Majority-class baseline: 50.9% accuracy (always predicting Machine down).

### Per-class results

Each cell shows **recall (%) / F1**. F1 is reported as zero for classes with no predictions.

| Version | Normal | Machine down | Network disconnection | Disk full |
| --- | ---: | ---: | ---: | ---: |
| v1 | 70.9 / 0.341 | 5.0 / 0.095 | 68.6 / 0.425 | 35.6 / 0.525 |
| v2.1 | 50.9 / 0.322 | 6.4 / 0.116 | 77.1 / 0.360 | 42.2 / 0.535 |
| v2.2 | 52.7 / 0.343 | 0.0 / 0.000 | 77.1 / 0.316 | 51.1 / 0.657 |
| v2.3 | 63.6 / 0.519 | 50.0 / 0.651 | 85.7 / 0.522 | 55.6 / 0.588 |
| v2.4 | 72.7 / 0.593 | 50.0 / 0.636 | 100 / 0.609 | 55.6 / 0.625 |
| v3 | 63.6 / 0.467 | 21.4 / 0.343 | 71.4 / 0.385 | 66.7 / 0.667 |
| v4 | 54.5 / 0.400 | 46.4 / 0.605 | 71.4 / 0.455 | 44.4 / 0.533 |
| v5 | 72.7 / 0.533 | 75.0 / 0.808 | 71.4 / 0.714 | 55.6 / 0.714 |
| v5.1 | 81.8 / 0.562 | 60.7 / 0.723 | 71.4 / 0.625 | 55.6 / 0.714 |
| v5.2 | 81.8 / 0.562 | 75.0 / 0.824 | 71.4 / 0.769 | 55.6 / 0.714 |
| v6 | 72.7 / 0.552 | 75.0 / 0.792 | 71.4 / 0.714 | 55.6 / 0.714 |
| GPT-6.2 Sol zero-shot (XHigh) - Native GPT Harness | 45.5 / 0.435 | 60.7 / 0.708 | 100 / 0.875 | 55.6 / 0.435 |
| GPT-6.2 Sol few-shot (XHigh) - Native GPT Harness | 63.6 / 0.483 | 78.6 / 0.815 | 71.4 / 0.769 | 55.6 / 0.714 |

### Findings

Few-shot prompting increased Qwen3 accuracy from 28.7% (v2.2) to 58.2% (v2.3), followed by 61.8% (v2.4) with revised context management. Dense and hybrid retrieval underperformed BM25 with Qwen3; one possible explanation is that semantically related chunks displace exact diagnostic signatures in the ranking.

Qwen4 retained the same core agent design with larger token and retrieval budgets. The expanded prompt (v5.1) performed worse than v5; returning to the shorter prompt produced the best result, **72.7% (40/55)**. Hybrid (v6) reached 70.9% (39/55), with 32% fewer tool calls but more returned chunks. This does not establish lower latency or cost.

| Qwen4 retrieval | Tool calls | Returned chunks | Empty results |
| --- | ---: | ---: | ---: |
| BM25 (v5.2) | 513 | 1,558 | 168 |
| Hybrid (v6) | 349 | 1,746 | 0 |

GPT-6.2 XHigh improved from 61.8% (34/55) to 70.9% (39/55) with the domain-specific prompt and few-shot examples. Disk full precision increased from 35.7% to 100%, while recall stayed at 55.6%. Machine down recall improved, but Network disconnection recall fell from 100% to 71.4%. The few-shot run and Qwen4 BM25 classified 38 applications correctly in common and missed the same 14. Most remaining Qwen4 BM25 errors are failures classified as Normal.

The best custom agent matched or slightly exceeded GPT-6.2 in these runs without fine-tuning, illustrating the value of task-specific retrieval, prompting and agent design on this dataset.

### Limitations

The same 55 applications were used for development and evaluation, and few-shot examples originate from the same dataset. Results therefore do not establish held-out generalization. Prompting, retrieval limits, chunk overlap (5 lines in early BM25, 10 in later versions) and token budgets vary across versions. GPT-6.2 is a best-effort system-level comparison, not a controlled model benchmark: it analyzed the full corpus and could correlate applications, whereas Qwen investigated each separately. The GPT prompting change combines examples and diagnostic guidance. External tool use, reasoning consumption and actual server-side settings were not independently verified. Most configurations were run only once, so small differences should not be overinterpreted.

## Architecture

```mermaid
flowchart TD
    A[Incident] --> B[LLM agent]
    B --> C{Tool calls?}
    C -->|Yes| D[MCP server]
    D --> E[Metrics / deployment / service logs]
    D --> H[Runbook retrieval]
    D --> I[Hadoop log search]
    E --> B
    H --> B
    I --> B
    C -->|No| F[Final answer]
    G[Runbooks] --> H
    J[LogHub Hadoop logs] --> I
    I --- K[Substring / BM25 / Dense / Hybrid RRF]
```

## Stack

Python · Qwen3-8B · Qwen4-35B-A3B-FP8 · vLLM · RunPod Serverless · MCP · SentenceTransformers · NumPy · requests · LogHub · BM25S · BGE-M3 · Qdrant · RRF

## Future work

- evaluate on held-out applications and repeat runs under matched settings
- measure retrieval quality, token consumption, latency and cost under matched retrieval budgets
