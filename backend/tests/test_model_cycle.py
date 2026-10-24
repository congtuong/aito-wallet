"""The two model modules must not form an import cycle.

``CashOutLineSplit.transfer`` and ``Transfer.split`` point at each
other. A TYPE_CHECKING import on each side makes the two modules a
cycle in the import graph — which is what sentrux's acyclicity metric
counts. The relationship targets are strings instead, so SQLAlchemy
resolves them from the registry at mapper setup and neither module
imports the other.
"""
import ast
import pathlib

import pytest
from sqlalchemy.ext.asyncio import AsyncSession


def _module_imports(path: pathlib.Path, module: str) -> bool:
    """True if *path* imports *module* at all (any form)."""
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == module:
            return True
        if isinstance(node, ast.Import) and any(
            alias.name == module for alias in node.names
        ):
            return True
    return False


def test_cash_out_model_does_not_import_transfer():
    """cash_out.py must not import transfer.py — that is the cycle."""
    path = pathlib.Path("courtpay/models/cash_out.py")
    assert not _module_imports(path, "courtpay.models.transfer")


def test_transfer_model_does_not_import_cash_out():
    """transfer.py must not import cash_out.py — that is the cycle."""
    path = pathlib.Path("courtpay/models/transfer.py")
    assert not _module_imports(path, "courtpay.models.cash_out")


@pytest.mark.asyncio
async def test_relationship_still_resolves_at_runtime(db_session: AsyncSession):
    """The string targets still configure into real relationships."""
    from sqlalchemy.orm import configure_mappers

    from courtpay.models.cash_out import CashOutLineSplit
    from courtpay.models.transfer import Transfer

    configure_mappers()

    # Both sides are live relationship attributes, not plain columns.
    assert hasattr(Transfer.split, "property")
    assert hasattr(CashOutLineSplit.transfer, "property")

    # And the back_populates pairing still holds.
    assert Transfer.split.property.back_populates == "transfer"
    assert CashOutLineSplit.transfer.property.back_populates == "split"
