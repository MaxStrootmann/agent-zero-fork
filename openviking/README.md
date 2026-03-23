# OpenViking Integration for Slimkees

This deployment adds **OpenViking** as a dedicated external context database for the Slimkees Agent Zero stack.

It does not replace the existing Agent Zero memory system or the current ChatGPT-compatible model routing through `cli-proxy-api-slimkees`. Instead, it adds a second context layer focused on richer resource indexing and context-aware retrieval.

## What is running

- `agent-zero-slimkees`: main UI, orchestration, tool execution, local FAISS memory
- `cli-proxy-api-slimkees`: OpenAI-compatible model gateway used by chat, util, and browser models
- `openviking-slimkees`: external context database and retrieval service
- `caddy`: public HTTPS reverse proxy

## High-Level Architecture

```mermaid
flowchart LR
    User[User in browser]
    Caddy[Caddy reverse proxy]
    A0[Agent Zero Slimkees]
    CLI[CLI Proxy API<br/>model gateway]
    OV[OpenViking<br/>context database]
    Files[Slimkees knowledge / skills / projects]
    LLM[LLM providers]

    User --> Caddy
    Caddy --> A0
    A0 --> CLI
    CLI --> LLM
    Files --> OV
    A0 -. prompt-time retrieval .-> OV
```

## Inner Workings

Agent Zero now uses two different context paths:

1. **Native Agent Zero memory path**
   - Automatic short-term and long-term memory
   - Local FAISS index
   - Existing memory recall and memorization extensions

2. **OpenViking external context path**
   - Indexed resources from Slimkees `skills/`, `projects/`, and `knowledge/`
   - Search based on current user request plus recent chat history
   - Prompt injection of matched OpenViking resources before the main LLM call

## Context Engineering Flow

```mermaid
sequenceDiagram
    participant U as User
    participant A0 as Agent Zero
    participant MR as Native memory recall
    participant OVX as OpenViking extension
    participant OV as OpenViking
    participant LLM as Chat model

    U->>A0: New request
    A0->>MR: Recall local memories and solutions
    A0->>OVX: Build OpenViking query
    OVX->>OV: POST /api/v1/search/search
    OV-->>OVX: Matched resources / memories / skills
    OVX-->>A0: Inject OpenViking context block
    A0->>LLM: System prompt + chat history + native memory + OpenViking context
    LLM-->>A0: Response / tool calls
    A0-->>U: Final answer
```

## Resource Sync Pipeline

OpenViking is populated separately from live chat requests. The sync script imports selected Slimkees directories into OpenViking so retrieval stays fast and deterministic.

```mermaid
flowchart TD
    S1[skills/]
    S2[projects/]
    S3[knowledge/]
    Sync[sync_resources.py]
    API[OpenViking resources API]
    IDX[OpenViking workspace and vector index]
    Search[OpenViking search/search]

    S1 --> Sync
    S2 --> Sync
    S3 --> Sync
    Sync --> API
    API --> IDX
    IDX --> Search
```

## Why this is useful

- Keeps model routing and context storage decoupled.
- Preserves existing Agent Zero behavior.
- Gives Slimkees a searchable, inspectable external context layer.
- Makes it easier to grow from lightweight memory recall into explicit context engineering.

## Files in this folder

- `ov.conf`: OpenViking server configuration
- `sync_resources.py`: imports Slimkees resources into OpenViking

## Operational Notes

- OpenViking retrieval is controlled by `A0_OPENVIKING_*` env vars in the Slimkees `.env`.
- The Agent Zero integration point is:
  - `python/extensions/message_loop_prompts_after/_52_openviking_context.py`
- The deployed OpenViking service and `.env` wiring are deployment-specific and are not included in this repo snapshot.
- The default retrieval namespace is:
  - `viking://resources/`

## Repo Copy Notes

- `ov.conf` in this repo is a sanitized template. Populate real API keys and endpoint values in deployment.
- Live service definitions, real `.env` values, and host-specific Docker wiring stay outside version control.

## Current Retrieval Defaults

- `A0_OPENVIKING_ENABLED=true`
- `A0_OPENVIKING_LIMIT=4`
- `A0_OPENVIKING_SCORE_THRESHOLD=0.25`
- `A0_OPENVIKING_HISTORY_CHARS=4000`

## Recommended Next Iterations

- Add project-aware target URIs so retrieval can scope to the active project.
- Sync selected chat artifacts or durable notes into OpenViking as curated resources.
- Add observer dashboards or diagnostics for OpenViking hit quality and latency.
