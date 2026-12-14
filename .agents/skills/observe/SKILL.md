---
name: observe
description: Add or review tracing for this Mistral App, verify traces in Mistral Studio, and query its Workflow metrics in Prometheus. Use when the user asks to observe, trace, instrument, or debug the app, its Mistral calls, business operations, agents, or tool calls.
---

# Observe a Mistral App

This app is already configured to send traces to Mistral Studio:

- `MISTRAL_SDK_TELEMETRY=dedicated` enables automatic spans from Python Mistral
  clients in standalone processes. When the app's Workflow worker deployment
  sets `MISTRAL_SDK_TELEMETRY=global`, SDK spans from activities join the
  provider installed by the Workflows SDK. The SDK recognizes chat,
  embeddings, agent creation and invocation, conversations, FIM completions,
  and OCR requests as GenAI operations.
- `OTEL_ENABLED=true` enables automatic tracing in Mistral Workflows services
  when the app includes them.
- The FastAPI API and the MCP server export their own spans to
  `MISTRAL_OTLP_TRACES_ENDPOINT` under the app's credential
  (`mistralai_capabilities.core.tracing`): FastAPI's request spans, FastMCP's
  tool spans, the outbound httpx calls, and the Mistral SDK's spans nested in
  them. A workflow the request starts lands in the same trace, as a second
  root rather than under the request's span. That provider applies the SDK's
  default redaction, as `dedicated` does: secrets such as API keys and bearer
  tokens, and personal data such as email addresses, are masked; prompt and
  response content is not. It switches the process from `dedicated` to
  `global` so the SDK's spans join it. Without a credential or the endpoint,
  or with `TELEMETRY_ENABLED=false` (the app's tests set it), it installs
  nothing. When the process already has a global OpenTelemetry tracer
  provider, for example from `opentelemetry-instrument`, it keeps that
  provider and leaves `MISTRAL_SDK_TELEMETRY` alone, so the request's spans go
  to that provider and, in `dedicated` mode, the SDK's spans are not recorded:
  the API or the MCP server logs a warning at startup. See below to choose.
- `caller_mistral_client()` never exports under a caller's token: its spans
  always go to the process's provider, as with `global`. Behind the Mistral
  Apps gateway, an API or MCP server that installs nothing (no
  `MISTRAL_API_KEY`, or `TELEMETRY_ENABLED=false`) therefore exports no SDK
  spans for its callers' calls.
- The `mistralai[telemetry]` extra supplies the OpenTelemetry SDK and exporter.

In any process, the API and the MCP server included, `dedicated` mode makes the
SDK skip automatic setup when the process already has a global OpenTelemetry
tracer provider, for example one installed by another library, and then emit no
spans at all. Choose deliberately: set `MISTRAL_SDK_TELEMETRY=global` for that
process to join the existing provider, or call `configure_telemetry(client, provider="dedicated")`
to attach an SDK-owned provider to that client. With `global`, SDK spans go to
the existing provider's exporter, which reaches Studio only if it targets the
Mistral OTLP endpoint, and the SDK's default secret/PII redaction does not
apply unless that exporter is wrapped in `RedactingSpanExporter`, as the API's
is; otherwise use `provider="dedicated"` to send redacted spans to Studio.

For a dedicated Mistral Studio deployment, configure both tracing providers:

- Set `MISTRAL_OTLP_TRACES_ENDPOINT` to the full SDK OTLP/HTTP endpoint, for
  example `https://<studio-host>/telemetry/v1/traces`. If the app includes the
  Helm chart, override it once at `global.observability.mistralOtlpTracesEndpoint`.
- Set the app's `WORKFLOWS_BASE_URL` to the deployment base URL. The worker
  passes it to the Workflows SDK, which derives its authenticated telemetry
  endpoint from that URL; SDK spans emitted by activities use the same global
  provider.

Do not add setup code just to enable tracing. Existing SDK clients read
`MISTRAL_API_KEY` and lazily use the provider selected for their process.

Core's `utils.telemetry.configure_telemetry`, if the app calls it, emits
evaluation log records. It is separate from SDK tracing and should remain intact.

## Instrument what automatic tracing cannot see

Add custom spans only for meaningful application-owned operations, such as a
business workflow step or tool execution. Use the tracer attached to the same
Mistral client so custom spans and automatic SDK spans form one trace:

```python
from mistralai.extra.observability import get_telemetry_tracer

# Reuse the Mistral client the application already uses.
tracer = get_telemetry_tracer(client, __name__)

# Use the stable name from the application's registered tool catalog.
with tracer.start_as_current_span(
    f"execute_tool {tool_name}",
    attributes={
        "gen_ai.operation.name": "execute_tool",
        "gen_ai.tool.name": tool_name,
    },
):
    result = run_tool()
```

Follow these rules:

- For tool calls, use `execute_tool <registered tool name>`. Registered tool names
  are bounded and stable; never put arguments or other user values in a span name.
- Follow the [OpenTelemetry GenAI span conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-spans/#execute-tool-span)
  for span names and attributes whenever the operation has a standard representation.
- Prompt and response content, including tool arguments and results, is useful
  observability data. Capture it using the standard GenAI fields when it helps
  debugging or evaluation.
- Never attach API keys, authorization headers, credentials, or other secrets.
  Treat captured content as application data and follow the workspace's access,
  retention, and personal-data policies.
- Let uncaught exceptions propagate through `start_as_current_span`; it records
  them and marks the span as failed. Record an exception manually only when the
  application catches and converts or suppresses it.
- Do not duplicate Mistral SDK, HTTP client/server, or Workflow spans that are
  already emitted automatically.
- Prefer a few spans at operation boundaries over tracing every helper.

Do not call `mistralai.extra.observability.configure_telemetry` unless the user
explicitly needs to replace the configured provider, or an existing global
OpenTelemetry provider prevents automatic setup (see above).

## Metrics

The Workflows SDK exports worker metrics over OTLP, to Studio by default. When
the app runs on Docker Compose, the stack also runs Prometheus and an Alloy
collector, and the API's, the worker's, the agent's and the MCP server's
`OTEL_METRICS_ENDPOINT` point at Alloy, which forwards every metric to both
Prometheus and Studio. Query them at
`http://localhost:9090` (`PROMETHEUS_PORT`); see `deploy/compose/README.md`. The
Helm chart deploys the same stack (`global.metrics`, see `deploy/helm/README.md`). An
explicit `OTEL_METRICS_ENDPOINT` replaces Studio, so any other collector you
point the worker at must forward to Studio itself.

Every client from `utils.mistral` records `gen_ai.client.operation.duration` and
`gen_ai.client.token.usage` per GenAI call, by `gen_ai.operation.name` and model,
through the process's meter provider; the worker exports them with its own metrics.
Model calls made through the workflows plugin (`mistralai.workflows.plugins.mistralai`: its
`get_mistral_client()` client and its activities, such as `lechat.chat_parse_to_model`,
`mistralai_chat_parse` and `mistralai_ocr`) are not in `gen_ai.client.*`. The agent-run capabilities
(`agent-run-approval-gate`, `-batch-triage`, `-control-assessment`, `-playbooks`,
`-root-cause-analysis`) and `insights-briefing-report` make theirs that way until they move to
`utils.mistral`; to see which installed
capabilities still do, search the app and its installed `mistralai_capabilities` packages for
`workflows.plugins.mistralai`.

The FastAPI API exports `http.server.request.duration` and `http.server.active_requests`
per route and status, `http.client.request.duration` (seconds; the API adds `http` to
`OTEL_SEMCONV_STABILITY_OPT_IN` unless it already names `http` or `http/dup`) for its outbound
httpx calls, plus the API's Mistral calls, to `OTEL_METRICS_ENDPOINT`. Unset, the API exports no metrics. The
kubelet and Compose probes (`/api/health/live`, `/startup`, `/ready`) are left out of
`http.server.*` and of the API's spans; `/api/health` is recorded.

Capability metrics follow one convention, so a dashboard can be written before reading the code.
A package's metrics are named `<package>.*` after its import name (`cache.lookups`), under the meter
`mistralai_capabilities.<package>`, with the outcome in an attribute, never in the name, and a
unit that is `s` or a UCUM annotation matching the name (`{lookup}`, `{attempt}`). Attribute
keys are bare (`outcome`, `decision`, `feature` holding the capability id) except semconv ones
(`error.type`, `http.*`, `gen_ai.*`). `outcome` says how the counted thing ended: `success`; `error`
when an exception was raised, always with `error.type` (the HTTP status code when the error carries
a response, else the exception's class `__qualname__`); `failed` for a negative result without an
exception; `timeout`; `cancelled`, never counted as `error` or `success`; or the metric's own words
(`hit`, `miss`, `coalesced`). `status` is only a record's stored status copied as is; `verdict` or
`decision` a judgment by a model, person or policy; `state` a state reached; `reason` why something
was refused or skipped. Every histogram passes explicit advisory buckets (seconds: `0.01 * 2**i`;
small counts: the integers up to their cap), and a Temporal activity's metric records after the
commit that moved its state, counting `error` only on the last attempt. To list what exists, query
Prometheus at `/api/v1/label/__name__/values`; each installed package's `_metrics.py` defines its
metrics and its CHANGELOG lists them. In tests, the `metric_reader` fixture's
`total(name, attributes)` sums what the code under test recorded (a histogram's recordings
counted), and `points(name, attributes)` returns the points.

## Verify

1. Set `MISTRAL_API_KEY` to a key for the target workspace. Trace ingestion does
   not require Studio observability access.
2. Run the app and exercise the instrumented path at least once.
3. Read the traces. [Studio Trace Explorer](https://console.mistral.ai/observability/traces)
   requires Studio observability access for your workspace and an Org Admin,
   Workspace Admin, or Observability Viewer role. Workflow traces also have an
   independent Workflows read path that does not require that access. Traces
   normally appear within a few seconds.
4. If traces are not ingested, confirm the process has `MISTRAL_SDK_TELEMETRY=dedicated`
   (or `global` in a Workflow worker; the API and the MCP server switch
   `dedicated` to `global` themselves when they install their own export), no global
   OpenTelemetry provider was installed first in a `dedicated` process (the API
   and the MCP server log a warning when one was), the
   request uses a Mistral SDK client, and `MISTRAL_API_KEY` belongs to the target
   workspace. The API and the MCP server export nothing of their own without
   `MISTRAL_OTLP_TRACES_ENDPOINT` and a credential: on Mistral Apps, a service
   module has no service account, so set `MISTRAL_API_KEY` in its Secrets tab.

Reference: https://docs.mistral.ai/studio/observability/traces/send-traces
