"""cortexmem — A-Mem vector store + skill clustering for CourtPay agents.

This module is the package's **public API surface**. Import from here, never
from an internal module (``cortexmem.base``, ``cortexmem.manager``, ...) —
the internal tree is free to change shape.

Symbols resolve on first use (PEP 562), so importing this package stays
cheap and does not drag the whole implementation into the import graph.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

__all__ = [
    # base contracts
    "DecayProfile",
    "Embedder",
    "VectorDocument",
    "VectorStore",
    # orchestrator
    "MemoryManager",
    # extraction
    "LLMExtractor",
    # stores
    "QdrantVectorStore",
    # profile store
    "FileUserProfileStore",
    "MemoryNote",
    "PostgresUserProfileStore",
    "UserProfileStore",
    "UserSkillProfile",
]

if TYPE_CHECKING:  # pragma: no cover - import-time typing only
    from cortexmem.base import DecayProfile, Embedder, VectorDocument, VectorStore
    from cortexmem.llm_extract import LLMExtractor
    from cortexmem.manager import MemoryManager
    from cortexmem.profile_store import (
        FileUserProfileStore,
        MemoryNote,
        UserProfileStore,
        UserSkillProfile,
    )
    from cortexmem.profile_store_pg import PostgresUserProfileStore
    from cortexmem.stores.qdrant import QdrantVectorStore

# Public symbol -> the internal module that defines it.
_LAZY_EXPORTS = {
    "DecayProfile": "cortexmem.base",
    "Embedder": "cortexmem.base",
    "VectorDocument": "cortexmem.base",
    "VectorStore": "cortexmem.base",
    "MemoryManager": "cortexmem.manager",
    "LLMExtractor": "cortexmem.llm_extract",
    "QdrantVectorStore": "cortexmem.stores.qdrant",
    "FileUserProfileStore": "cortexmem.profile_store",
    "MemoryNote": "cortexmem.profile_store",
    "UserProfileStore": "cortexmem.profile_store",
    "UserSkillProfile": "cortexmem.profile_store",
    "PostgresUserProfileStore": "cortexmem.profile_store_pg",
}


def __getattr__(name: str) -> object:
    """Resolve a public symbol on first access (PEP 562)."""
    module_name = _LAZY_EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    import importlib

    return getattr(importlib.import_module(module_name), name)


def __dir__() -> list[str]:
    return sorted(__all__)
