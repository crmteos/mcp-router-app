"""Versioned public LLM-router API: model registry, provider registry, completions.

Declares no FastAPI auth dependency: access is the app gateway's concern. Everything
here reads and writes the router tables through `api.llm_router`.
"""

from fastapi import params

segment = "v1"

dependencies: tuple[params.Depends, ...] = ()
