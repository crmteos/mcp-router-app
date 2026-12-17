# mcp-router-app — LiteLLM Routing Coder

A repository-aware coder agent for LiteLLM routing, with bounded file/Git/test tools, read-only LiteLLM Admin API access, and an isolated RSI experiment runner.

## Run the agent

Set `LITELLM_MODEL_KEY` to a key restricted to the `auto-smart` model alias. A separate host-side `LITELLM_READONLY_KEY` is optional for read-only inventory/spend inspection; do not pass a master key into the agent container. Copy `.env.example` to `.env` and fill values locally; `.env` is ignored by Git. For first deployment, attach the service to the existing `minds_default` Docker network (or configure the matching external network) and set `LITELLM_BASE_URL=http://litellm:4000`.

Start with `docker compose up --build -d litellm-routing-coder`. The A2A endpoint is `http://127.0.0.1:4020/a2a`; the card is at `http://127.0.0.1:4020/.well-known/agent-card.json`. `python register_agent.py` previews a registration payload; applying it requires a human operator, an explicit confirmation flag, and a private Admin key supplied only for that one command. Set `AGENT_PUBLIC_URL` to an address that LiteLLM can reach.

At first startup, the service copies the read-only repository mount into a persistent private workspace and initializes a local baseline commit. The agent edits that copy, runs Python tests there, and reports its branch/diff. It cannot write the canonical checkout, use arbitrary shell, commit/push to a remote, open a PR, deploy, or access the LiteLLM Admin API. Human review and CI remain required before promoting workspace changes.

## RSI experiment sandbox

Put disposable experiment code under `experiments/`. Run `./sandbox/run-experiment.ps1 -Script experiments/smoke.py` or `docker compose --profile rsi run --rm rsi-sandbox /work/experiments/smoke.py`. The sandbox uses `--network none`, a read-only root filesystem, non-root UID, dropped Linux capabilities, no-new-privileges, PID/memory/CPU limits, read-only experiment input and a dedicated output directory. The PowerShell runner enforces a host-side timeout and stops only its own sandbox container. Do not mount credentials or the Git working tree into it.

Experimental conclusions are not promoted to reusable lessons based on the model's claim alone. The runner saves candidate output marked `independent_verdict: PENDING`; it does not certify its own result. A human or separate independent verifier must examine the evidence and record a decision outside the agent workspace before any lesson is reused. The agent cannot read or modify candidate-result files or memory. Infrastructure errors remain a separate status. Keep runs under the ignored `sandbox/runs/` directory and manually review lessons before updating routing policy.

For stronger host-level microVM isolation, use Docker Sandboxes (`sbx`) on a host where it is installed and configured; the Compose sandbox is an additional container boundary, not a microVM. The separate `admin_read.py` host utility supports model inventory, bounded spend logs, and redacted key metadata only when `LITELLM_READONLY_KEY` is configured. This environment currently has no dedicated read-only Admin key, so those live reads are not enabled.

## Validate

Run `python -m unittest discover -s tests -v` and `docker compose config --quiet`. Build with `docker compose build litellm-routing-coder rsi-sandbox`.
