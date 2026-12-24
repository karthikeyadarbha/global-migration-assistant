# Stage 2: model engines and containers

Dec 24, 2026 · @Kartheek Darbha

llama.cpp serves the installed app and the invite-only hosted beta. vLLM takes over the hosted service before user load outgrows llama.cpp. Both sit behind one model gateway.

## Frozen decisions

Six rules hold from this freeze. They apply to both engines.

| Decision | What it means |
| --- | --- |
| Hosted service | llama.cpp for the invite-only beta, then vLLM. Tests run on vLLM from the first release |
| Installed app | llama.cpp is bundled directly in the app. Ollama is not part of the shipped app |
| One gateway | The agent reaches a model only through the model gateway, never through an engine |
| Facts without a model | The deterministic core works with no model loaded |
| Numbers and rules | They come from stored, dated records and code, never from the model |
| Same tests on both | Every release runs the same agent test set on both engines |

## Verdicts on the engine options

Two engines are needed. The other three are not, for now.

- **vLLM for the hosted service: needed, serving users after the beta.** It serves models on GPU servers through an OpenAI-compatible API. Cost: a rented GPU for test runs from the first release, then GPU hosting. Neither is priced yet.
- **llama.cpp for the installed app and the hosted beta: needed.** It is the only route that runs a model on a laptop with no server. Cost: packaging for each operating system, a large model download, and a second test run per release.
- **Ollama in the shipped app: not needed.** It is built on llama.cpp, so bundling llama.cpp directly avoids an extra layer. Developers may still use it for testing. Cost: none.
- **SGLang as a hosted alternative: premature.** It may be faster on our workload, which repeats a long fixed prompt. We need a benchmark on that workload before choosing it. Cost: one benchmark run on a GPU.
- **TGI: not needed.** Hugging Face has put it in maintenance mode since 11 December 2025. Cost: none.

## Build order and checks

The hosted beta ships first, on llama.cpp. vLLM is tested from that same release, so differences show up early. Running two engines roughly doubles the test runs for each release.

**Two challenges**

- **One model, two behaviours.** Tool calling differs by engine and by model, so a model that picks tools well on vLLM may not do so on llama.cpp. The gateway normalises tool calls, and every release runs the same agent test set on both engines.
- **Different model files.** vLLM loads standard Hugging Face weights. llama.cpp needs GGUF files, usually compressed to run on a laptop, and a compressed model may explain things less well. Numbers and rules still come from stored records and code, so this risk is limited to explanation quality. We set a quality bar for the laptop model before it ships.

**Build order**

1. Define the gateway’s interface for both engines.
2. Ship the invite-only hosted beta on llama.cpp, with the same tests passing on vLLM.
3. Build the installed app on llama.cpp.
4. Move the hosted service to vLLM before the load test starts failing.

**Five rules that prevent lock-in**

1. The app talks only to the model gateway, never directly to an engine.
2. No feature that only one engine has.
3. The same base model on both: GGUF files for llama.cpp, standard weights for vLLM.
4. Before every release, the same agent tests run on llama.cpp and on vLLM using a rented GPU.
5. Before more users are invited, a load test runs against an agreed response-time target.

## Data storage (frozen)

PostgreSQL holds the hosted master records and SQLite serves the installed app. This is an operational store with history, not a separate analytical database.

| Area | Decision |
| --- | --- |
| Updates to the installed app | Versioned, signed SQLite snapshots, downloaded by country; a person’s saved inputs stay in a separate local file |
| History | New values are added as dated, sourced rows, never overwritten |
| Averages and trends | Calculated by code, showing years used and gaps; “not enough history” when data is short |
| Text search | Keyword search first (PostgreSQL full-text, SQLite FTS5) |
| Meaning-based search | Added inside the same databases when a 30–50 question test shows misses, likely once non-English sources arrive |
| Separate vector database or DuckDB | Not used now; DuckDB reconsidered for large trend analysis |
| Consistency | One data-access layer, with the same tests on both databases |

**Built for more countries**

- Every record carries destination and origin country
- Each country shows verified, unverified or not covered
- A new country is added as source settings; unusual websites may need custom work
- Countries are added in waves sized to reviewer capacity

Review work is the scaling limit. As an assumption to measure in the pilot: 200 countries × 20 pages, each changing twice a year, is about 22 reviews a day, or 5.5 hours at 15 minutes each.

## Development environment (frozen)

Production-grade here means the same software and tests, not the same hardware.

| Level | What runs there | What it proves | Cost |
| --- | --- | --- | --- |
| Developer’s Mac (24 GB) | App, gateway and database in containers; the model runs directly on macOS | The code works, including with llama.cpp | No hosting cost |
| Automated checks on every commit | Tests with a stand-in model, no GPU | Numbers, rules and gateway behaviour still hold | Depends on the CI service |
| Staging before each release | The hosted setup, plus a rented NVIDIA GPU running vLLM | The release behaves as expected on both engines | GPU time by the hour, not yet priced |

Also frozen: trial Granite 4.2 8B and Qwen3.5-9B and keep one. Set 16 GB as the installed app’s minimum; smaller machines still show records and figures without a model.

## Beta starting assumptions

The beta is capped at US$75 a month for 10–20 invited testers, with chat open one hour a day. These are starting values to revise after the first month.

| Item | Assumption | Per month |
| --- | --- | --- |
| Beta GPU (24 GB, L4 class) | 1 hour a day, about $0.69 an hour ([provider median](https://gpurentalprices.com/)) | $21 |
| vLLM tests before releases | 20 GPU hours | $14 |
| Small server for app, database and change monitor | A guess, not yet priced | $25 |
| **Total** |  | **about $60** |

- Chat runs in a fixed slot, such as 9–10 pm IST; records and figures stay available all day without the model
- The GPU starts just before the slot and shuts down automatically
- Response-time target: first words within 5 seconds, full answer within 30
- Hosting is chosen after a one-week trial, avoiding community-hosted machines
- Not counted: people’s time, a legal adviser, paid data sources, disk storage for a stopped server

## Open items before the container freeze

The container view can be drawn with these still open, but the freeze waits for them.

- [ ] Choose the first model, checked for both weight formats (Hugging Face and GGUF)
- [ ] Choose the hosting provider for the hosted service
