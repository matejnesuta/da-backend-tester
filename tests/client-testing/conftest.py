"""pytest configuration and fixtures for DA backend tester"""

import os
import copy
import json
import shutil
import pytest
from pathlib import Path
from dotenv import load_dotenv
from syrupy.extensions.json import JSONSnapshotExtension

from src.tester.models import ClientType, AnalysisType
from src.tester.discovery import TestDiscovery
from src.tester.runner import ClientRunner


# Load environment variables — check local dir first, then project root
_local_env = Path(__file__).parent / ".env"
_root_env = Path(__file__).parents[2] / ".env"
for _env_path in (_local_env, _root_env):
    if _env_path.exists():
        load_dotenv(_env_path, override=False)
        break


def _deep_sort(obj):
    """Recursively sort all lists and normalize numbers in a nested dict/list structure."""
    if isinstance(obj, dict):
        return {k: _deep_sort(v) for k, v in obj.items() if not (k == "warnings" and v == {})}
    if isinstance(obj, list):
        sorted_items = [_deep_sort(item) for item in obj]
        try:
            return sorted(sorted_items, key=lambda x: json.dumps(x, sort_keys=True))
        except TypeError:
            return sorted_items
    if isinstance(obj, float) and obj.is_integer():
        return int(obj)
    if isinstance(obj, str):
        # Normalize temp paths in strings
        import re
        # Replace /tmp/trustify-test-XXXXX or /tmp/trustify-batch-test-XXXXX with placeholder
        obj = re.sub(r'/tmp/trustify-(?:batch-)?test-[a-z0-9_]+', '/tmp/trustify-test-NORMALIZED', obj)
    return obj


def normalize_result(result, strip_licenses=True):
    """Normalize an analysis result for comparison: remove timestamps and sort lists.

    Args:
        result: The analysis result to normalize
        strip_licenses: If True, remove license fields (for component/stack tests).
                       If False, preserve licenses (for license tests).
    """
    normalized = copy.deepcopy(result)
    if isinstance(normalized, dict):
        if "metadata" in normalized and "timestamp" in normalized["metadata"]:
            del normalized["metadata"]["timestamp"]

        normalized.pop("packageManager", None)

        # Only strip licenses for non-license analysis
        if strip_licenses:
            normalized.pop("licenseSummary", None)
            normalized.pop("licenses", None)
        else:
            # For license analysis, remove null optional fields to normalize client differences
            # JavaScript client includes these as null, Java client omits them
            if normalized.get("fileLicense") is None:
                normalized.pop("fileLicense", None)
            if normalized.get("manifestLicense") is None:
                normalized.pop("manifestLicense", None)
    return _deep_sort(normalized)


class NormalizedAnalysisResultExtension(JSONSnapshotExtension):
    """
    Custom syrupy extension for vulnerability analysis result snapshots that normalizes data before comparison.
    This removes fields that can vary between runs (like timestamps) and strips license data.
    """

    def serialize(self, data, **kwargs):
        """Normalize analysis result data and serialize to JSON"""
        normalized = self._normalize_result(data)
        return super().serialize(normalized, **kwargs)

    @staticmethod
    def _normalize_result(result):
        return normalize_result(result, strip_licenses=True)


class LicenseAnalysisResultExtension(JSONSnapshotExtension):
    """
    Custom syrupy extension for license analysis result snapshots that normalizes data before comparison.
    This removes fields that can vary between runs (like timestamps) but preserves license data.
    """

    def serialize(self, data, **kwargs):
        """Normalize analysis result data and serialize to JSON"""
        normalized = self._normalize_result(data)
        return super().serialize(normalized, **kwargs)

    @staticmethod
    def _normalize_result(result):
        return normalize_result(result, strip_licenses=False)


@pytest.fixture
def snapshot(snapshot):
    """Configure snapshot to use our custom analysis result serializer (strips licenses)"""
    return snapshot.use_extension(NormalizedAnalysisResultExtension)


@pytest.fixture
def license_snapshot(snapshot):
    """Configure snapshot to use license analysis result serializer (preserves licenses)"""
    return snapshot.use_extension(LicenseAnalysisResultExtension)


def pytest_addoption(parser):
    """Add custom command-line options"""
    parser.addoption(
        "--testfiles-dir",
        action="store",
        default=None,
        help="Path to testfiles directory (default: /testfiles in container, ./testfiles otherwise)",
    )
    parser.addoption(
        "--java-client",
        action="store",
        default=None,
        help="Path to Java client JAR (default: TRUSTIFY_DA_JAVA_CLIENT env var)",
    )
    parser.addoption(
        "--js-client",
        action="store",
        default=None,
        help="Path to JavaScript client (default: TRUSTIFY_DA_JS_CLIENT env var)",
    )
    parser.addoption(
        "--ecosystem",
        action="append",
        default=None,
        help="Test only specific ecosystem(s) (can be specified multiple times)",
    )
    parser.addoption(
        "--client",
        action="append",
        default=None,
        help="Test only specific client(s): java or javascript (can be specified multiple times)",
    )


@pytest.fixture(scope="session")
def testfiles_dir(request):
    """Get the testfiles directory path (ecosystems subdirectory)"""
    custom_dir = request.config.getoption("--testfiles-dir")
    if custom_dir:
        return Path(custom_dir)

    # Default to /testfiles/ecosystems if running in container, otherwise ./testfiles/ecosystems
    if Path("/testfiles/ecosystems").exists():
        default_testfiles = Path("/testfiles/ecosystems")
    elif (Path(__file__).parent / "testfiles" / "ecosystems").exists():
        default_testfiles = Path(__file__).parent / "testfiles" / "ecosystems"
    else:
        # Fallback to old structure for backwards compatibility
        default_testfiles = Path("/testfiles") if Path("/testfiles").exists() else Path(__file__).parent / "testfiles"
    return default_testfiles


@pytest.fixture(scope="session")
def java_client_path(request):
    """Get the Java client path from CLI or environment"""
    cli_path = request.config.getoption("--java-client")
    return cli_path or os.getenv("TRUSTIFY_DA_JAVA_CLIENT")


@pytest.fixture(scope="session")
def js_client_path(request):
    """Get the JavaScript client path from CLI or environment"""
    cli_path = request.config.getoption("--js-client")
    return cli_path or os.getenv("TRUSTIFY_DA_JS_CLIENT")


@pytest.fixture(scope="session")
def backend_url():
    """Get the backend URL from environment"""
    return os.getenv("TRUSTIFY_DA_BACKEND_URL")


@pytest.fixture(scope="session")
def client_runner(java_client_path, js_client_path, backend_url):
    """Create a ClientRunner instance"""
    # Set environment variable for Python virtual env support
    # This allows the JavaScript client to handle Python projects by creating virtual envs
    if not os.getenv("TRUSTIFY_DA_PYTHON_VIRTUAL_ENV"):
        os.environ["TRUSTIFY_DA_PYTHON_VIRTUAL_ENV"] = "true"

    return ClientRunner(java_client_path, js_client_path, backend_url)


@pytest.fixture(scope="session")
def all_test_cases(testfiles_dir, request):
    """Discover all test cases"""
    test_cases = TestDiscovery.discover_test_cases(testfiles_dir)

    # Filter by ecosystem if specified
    ecosystems = request.config.getoption("--ecosystem")
    if ecosystems:
        test_cases = [tc for tc in test_cases if tc.ecosystem in ecosystems]

    return test_cases


@pytest.fixture(scope="session")
def available_clients(request, java_client_path, js_client_path):
    """Determine which clients are available to test"""
    # Check if specific clients were requested
    requested_clients = request.config.getoption("--client")

    clients = []
    if java_client_path and (not requested_clients or "java" in requested_clients):
        clients.append(ClientType.JAVA)
    if js_client_path and (not requested_clients or "javascript" in requested_clients):
        clients.append(ClientType.JAVASCRIPT)

    return clients


def pytest_configure(config):
    """Configure pytest with custom markers"""
    config.addinivalue_line(
        "markers", "component: mark test as component analysis test"
    )
    config.addinivalue_line(
        "markers", "stack: mark test as stack analysis test"
    )
    config.addinivalue_line(
        "markers", "license: mark test as license analysis test"
    )
    config.addinivalue_line(
        "markers", "license_detection: mark test as license detection behavior test"
    )
    config.addinivalue_line(
        "markers", "license_compatibility: mark test as license compatibility checking test"
    )
    config.addinivalue_line(
        "markers", "license_check_disabled: mark test for license check disabled functionality"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers automatically"""
    ecosystems = config.getoption("--ecosystem")

    # Map workspace test classes to the ecosystems they require
    _WORKSPACE_CLASS_ECOSYSTEMS = {
        "TestBatchAnalysis": {"npm", "pnpm"},
        "TestLockFileWalkUp": {"npm"},
    }

    selected, deselected = [], []
    for item in items:
        if ecosystems is not None:
            cls = getattr(item, "cls", None)
            cls_name = cls.__name__ if cls is not None else ""
            if cls_name in _WORKSPACE_CLASS_ECOSYSTEMS:
                relevant = _WORKSPACE_CLASS_ECOSYSTEMS[cls_name]
                if not relevant.intersection(ecosystems):
                    deselected.append(item)
                    continue

        # Add markers based on test parameters
        if hasattr(item, 'callspec'):
            params = item.callspec.params

            if 'analysis_type' in params:
                analysis_type = params['analysis_type']
                if analysis_type == AnalysisType.COMPONENT:
                    item.add_marker(pytest.mark.component)
                elif analysis_type == AnalysisType.STACK:
                    item.add_marker(pytest.mark.stack)
                elif analysis_type == AnalysisType.LICENSE:
                    item.add_marker(pytest.mark.license)

        selected.append(item)

    if deselected:
        config.hook.pytest_deselected(items=deselected)
    items[:] = selected
