"""The installed SDKs import and satisfy the minimum versions declared in pyproject.toml."""

import importlib
import tomllib
from importlib.metadata import version
from pathlib import Path

import pytest
from packaging.requirements import Requirement

PYPROJECT = Path(__file__).resolve().parent.parent / "pyproject.toml"
REQUIREMENTS = {
    req.name: req
    for req in map(Requirement, tomllib.loads(PYPROJECT.read_text())["project"]["dependencies"])
}


@pytest.mark.parametrize("module", ["langgraph", "langchain_core", "mcp", "review_graph"])
def test_sdk_imports(module: str):
    assert importlib.import_module(module).__name__ == module


@pytest.mark.parametrize("package", ["langgraph", "langchain-core", "mcp"])
def test_sdk_meets_declared_minimum(package: str):
    requirement = REQUIREMENTS[package]
    assert requirement.specifier, f"{package} has no declared minimum"
    assert requirement.specifier.contains(version(package), prereleases=True)
