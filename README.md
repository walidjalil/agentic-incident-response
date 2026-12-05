# Agentic Incident Response

An LLM-based agent for investigating and diagnosing system incidents through iterative tool calling and retrieval. The agent uses MCP to access logs, service metrics, deployment information and troubleshooting runbooks, deciding which evidence to retrieve as the investigation progresses.

The project covers two incident investigation scenarios: a simulated API failure and failure classification on a real-world Hadoop log corpus from LogHub containing **over 35 million tokens**. Rather than processing the full logs, the agent selectively retrieves relevant evidence through iterative tool calls. The experiments evaluate the impact of retrieval methods and context management strategies on classification performance using Qwen3-8B.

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
- `search_logs_bm25_v2(application_id, query, limit=2, chunk_size=50, overlap=10)` — BM25 over log chunks, returning up to five matches with source files and line ranges.
- `search_logs_dense(application_id, query, limit=2)` — BGE-M3 semantic search in Qdrant, filtered by application ID (up to five chunks).
- `search_logs_hybrid(app, query, limit=2)` — BM25 and dense retrieval combined using reciprocal rank fusion (RRF), returning up to five chunks.

## RAG

Runbook retrieval is exposed as an MCP tool rather than invoked automatically. Runbooks are chunked and embedded using SentenceTransformers; cosine similarity ranks the top-k chunks. Chunks and embeddings are cached in memory after the first retrieval.

## Hadoop logs

The agent searches application logs through MCP rather than receiving the full logs in context. The labeled LogHub Hadoop dataset covers Normal, Machine down, Network disconnection and Disk full. The smaller `Hadoop_2k` sample is used for development and debugging. Dense retrieval uses normalized 1024-dimensional BGE-M3 embeddings of 50-line chunks with 10-line overlap, stored in a persistent local Qdrant database and ranked by cosine similarity. Hybrid retrieval uses the same chunking for both methods, retrieves up to five candidates per method, and combines their rankings using reciprocal rank fusion (k=60). Identical chunks are matched by source file and line range. If BM25 returns no matches, the dense ranking is used.

## Evaluation

Qwen3-8B is evaluated on 55 labeled LogHub Hadoop applications (11 Normal, 28 Machine down, 7 Network disconnection, 9 Disk full). The first three versions use five runs each; v2.3, v2.4, v3 and v4 use one run each. The model runs via vLLM on RunPod (RTX 5090, 32 GB VRAM, 40,960-token context limit, temperature 0.2). Prompting, chunk overlap, output budgets and context management differ across versions, so differences cannot be attributed to retrieval alone.

### Retrieval versions

- **v1:** Case-insensitive literal substring search.
- **v2.1:** BM25 over individual log lines.
- **v2.2:** BM25 over 50-line chunks, at most five chunks per search. Older tool responses are shortened in model context but retained locally; output limit: 6,000 tokens.
- **v2.3:** v2.2 with few-shot prompting.
- **v2.4:** v2.3 with revised context management.
- **v3:** BGE-M3 dense retrieval with Qdrant, few-shot prompting and context management.
- **v4:** Hybrid retrieval (BM25 + BGE-M3 dense retrieval, RRF), few-shot prompting and context management.

### Overall results

| Version | Runs | Accuracy | Macro F1 | Weighted F1 |
| --- | ---: | ---: | ---: | ---: |
| v1 | 5 | 31.3% | 0.346 | 0.256 |
| v2.1 | 5 | 30.2% | 0.333 | 0.257 |
| v2.2 | 5 | 28.7% | 0.329 | 0.216 |
| v2.3 | 1 | 58.2% | 0.570 | 0.598 |
| v2.4 | 1 | **69.1%** | **0.671** | **0.705** |
| v3 | 1 | 43.6% | 0.465 | 0.426 |
| v4 | 1 | 50.9% | 0.498 | 0.533 |

Majority-class baseline: 50.9% accuracy (always predicting Machine down).

### Per-class results

Each cell shows **recall (%) / F1**. F1 is reported as zero for classes with no predictions.

| Version | Normal | Machine down | Network disconnection | Disk full |
| --- | ---: | ---: | ---: | ---: |
| v1 | 70.9 / 0.341 | 5.0 / 0.095 | 68.6 / 0.425 | 35.6 / 0.525 |
| v2.1 | 50.9 / 0.322 | 6.4 / 0.116 | 77.1 / 0.360 | 42.2 / 0.535 |
| v2.2 | 52.7 / 0.343 | 0.0 / 0.000 | 77.1 / 0.316 | 51.1 / 0.657 |
| v2.3 | 63.6 / 0.519 | 50.0 / 0.651 | 85.7 / 0.522 | 55.6 / 0.588 |
| v2.4 | 63.6 / 0.609 | 64.3 / 0.766 | 85.7 / 0.571 | 77.8 / 0.737 |
| v3 | 63.6 / 0.467 | 21.4 / 0.343 | 71.4 / 0.385 | 66.7 / 0.667 |
| v4 | 54.5 / 0.400 | 46.4 / 0.605 | 71.4 / 0.455 | 44.4 / 0.533 |

Multi-line retrieval alone (v2.2) improved Disk full F1 but reduced overall accuracy (79/275 correct). The model never predicted Machine down. With few-shot prompting (v2.3), accuracy rose to 32/55; revised context management (v2.4) reached 38/55. Machine down and Disk full recall improved, but seven Machine down cases were still classified as Network disconnection. Dense retrieval (v3) reached 24/55, including one invalid JSON output counted as incorrect. Machine down recall dropped to 21.4%, with 11 cases predicted as Network disconnection. Hybrid retrieval (v4) reached 28/55, matching the majority-class baseline and improving on dense retrieval by four correct classifications. Machine down recall increased from 21.4% to 46.4%, with precision of 86.7%, but Disk full recall fell from 66.7% to 44.4%. BM25 with few-shot prompting and revised context management (v2.4) remained the best-performing configuration. One possible explanation is that semantically related chunks can displace log chunks containing exact diagnostic signatures in the fused ranking. This has not been verified. The BM25 wrapper did not forward its overlap argument in the inspected code (underlying default: 5); v3 and v4 use 10. Controlled comparisons and repeated runs are needed to isolate retrieval effects.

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

Python · Qwen3-8B · vLLM · RunPod Serverless · MCP · SentenceTransformers · NumPy · requests · LogHub · BM25S · BGE-M3 · Qdrant · RRF

## Future work

- repeat single-run experiments under matched prompting, chunking and context budgets
- investigate retrieval quality for exact diagnostic signatures and measure latency across versions
