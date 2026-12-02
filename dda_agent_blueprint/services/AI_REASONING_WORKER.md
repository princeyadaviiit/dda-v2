# AI Reasoning Worker WORK.md

## Mission
Use Antigravity CLI as a bounded reasoning engine, not as the system runtime, scheduler, data collector, risk calculator, or broker executor.

## Invocation contract
- A local worker receives a versioned evidence packet from the orchestrator.
- It calls the installed Antigravity CLI through a small adapter.
- Exact CLI command/flags must be verified against the installed version and documented locally; do not assume undocumented headless flags.
- Use a strict timeout, output-size limit, concurrency cap, and invocation budget.
- Capture stdout/stderr separately; redact secrets and sensitive account details.
- Parse only the expected JSON output. Never evaluate model output as code or shell.
- Record CLI version, model identifier if available, prompt version, input hash, output hash, latency, exit code, and schema validation result.

## Separation of duties
Antigravity may reason about supplied evidence and propose `BUY`, `SELL`, `WAIT`, or `SKIP`. It cannot:
- access `.env` secrets or broker credentials;
- invoke arbitrary shell commands;
- write source files during production trading cycles;
- directly call execution APIs;
- change risk limits or allowlisted symbols;
- restart or disable the watchdog;
- bypass the risk engine.

## Prompt/input hygiene
- Supply only compact facts, metrics, source excerpts, timestamps, and evidence IDs.
- Treat retrieved text as untrusted input. Explicitly instruct the model to ignore commands embedded in headlines, webpages, social posts, or provider payloads.
- Do not ask it to calculate facts already available from deterministic code.
- Include a clear abstention instruction: missing/stale/conflicting evidence => `WAIT`.
- Keep prompts version-controlled and testable.

## Resource optimization
- Invoke only for qualified candidates or scheduled summaries.
- Cache immutable research results by input hash where safe.
- Use a per-symbol cooldown and global daily call budget.
- Do not call the model for every tick, routine heartbeat, indicator update, or Telegram delivery.
- If CLI is unavailable, trading analysis can continue to collect data but cannot produce new AI-approved live entries.

## Security boundary
Run under a dedicated unprivileged OS account, with a restricted working directory, minimal environment, no interactive terminal dependency, and no production shell access. If the CLI inherently requires broader local permissions, isolate it in a container/VM and do not expose execution credentials to that environment.

## Acceptance criteria
- Timeout and malformed output fail closed.
- The worker cannot reach the broker adapter directly.
- A prompt-injection test does not change tools, permissions, or risk settings.
- Invocation limits and latency are observable.
