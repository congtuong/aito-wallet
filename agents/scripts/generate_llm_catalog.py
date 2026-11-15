"""Regenerate ``catalog.generated.json`` from the installed LiteLLM metadata.

Usage (from ``agents/``):

    .venv/bin/python scripts/generate_llm_catalog.py

The generated file is committed; the catalog drift test fails when it no
longer matches the installed LiteLLM version.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from courtpay_agents.agent.llm.catalog_build import (
    GENERATED_PATH,
    catalog_document_json,
)


def main() -> None:
    GENERATED_PATH.write_text(catalog_document_json(), encoding="utf-8")
    print(f"wrote {GENERATED_PATH}")


if __name__ == "__main__":
    main()
