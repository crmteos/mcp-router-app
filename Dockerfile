FROM python:3.12-slim AS tooling
WORKDIR /build
COPY requirements.txt /build/requirements.txt
RUN python -m pip install --no-cache-dir --target=/tooling -r /build/requirements.txt

FROM dhi.io/python:3.12-debian13
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/tooling AGENT_HOST=0.0.0.0 AGENT_PORT=4020 CODER_WORKSPACE=/workspace
WORKDIR /app
COPY --from=tooling /tooling /opt/tooling
COPY agent.py agent_config.json bootstrap_workspace.py openai_bridge.py /app/
USER 65532:65532
EXPOSE 4020
CMD ["python", "/app/agent.py"]
