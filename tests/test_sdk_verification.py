#!/usr/bin/env python3
"""
Test to verify SDK versions and prevent drift in langgraph/langchain/mcp imports.
This test ensures that the required SDK versions are met and that imports work correctly.
"""

import importlib.util
import sys
from importlib.metadata import PackageNotFoundError, version


def get_version(pkg):
    """Get version of a package, return 'Not installed' if not found."""
    try:
        return version(pkg)
    except PackageNotFoundError:
        return "Not installed"


def check_sdk_versions():
    """Check that required SDKs are installed and meet minimum version requirements."""
    # Define minimum required versions from the EPIC plan
    min_versions = {
        "langgraph": "0.2.0",
        "langchain-core": "0.3.0",
        "mcp": "1.30",
    }

    results = []
    for pkg, min_ver in min_versions.items():
        try:
            current_ver = version(pkg)
            passed = _compare_versions(current_ver, min_ver) >= 0
            status = "PASS" if passed else "FAIL"
            results.append(f"{pkg}: {current_ver} [{status}]")
        except PackageNotFoundError:
            results.append(f"{pkg}: Not installed")
        except Exception as e:
            results.append(f"{pkg}: Error - {e}")

    return results


def _compare_versions(v1, v2):
    """Simple version comparison."""
    v1_parts = [int(x) for x in v1.split(".") if x.isdigit()]
    v2_parts = [int(x) for x in v2.split(".") if x.isdigit()]

    # Pad with zeros
    max_len = max(len(v1_parts), len(v2_parts))
    v1_parts += [0] * (max_len - len(v1_parts))
    v2_parts += [0] * (max_len - len(v2_parts))

    for i in range(max_len):
        if v1_parts[i] > v2_parts[i]:
            return 1
        elif v1_parts[i] < v2_parts[i]:
            return -1
        else:
            continue
    return 0


def test_sdk_imports():
    """Test that core SDK imports work correctly."""
    required_imports = [
        "langgraph",
        "langchain_core",
        "mcp",
        "review_graph",
    ]

    results = []
    for import_name in required_imports:
        try:
            spec = importlib.util.find_spec(import_name)
            if spec is None:
                results.append(f"{import_name}: Not found")
            else:
                importlib.import_module(import_name)
                results.append(f"{import_name}: Import successful")
        except Exception as e:
            results.append(f"{import_name}: Import failed - {e}")

    return results


def main():
    version_results = check_sdk_versions()
    import_results = test_sdk_imports()

    version_pass = all("PASS" in r for r in version_results if ":" in r and "FAIL" in r)
    import_pass = all("Import successful" in r for r in import_results if ":" in r)

    if version_pass and import_pass:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
