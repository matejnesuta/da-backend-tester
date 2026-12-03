# Trustify DA Backend Tester

Automated testing framework for [Trustify DA Java Client](https://github.com/guacsec/trustify-da-java-client) and [Trustify DA JavaScript Client](https://github.com/guacsec/trustify-da-javascript-client).

## Overview

This tester validates **backend response consistency** across multiple package ecosystems using snapshot testing:

- **Maven** (Java)
- **Gradle** (Groovy & Kotlin DSL)
- **NPM** (JavaScript/Node.js)
- **pnpm** (JavaScript/Node.js)
- **Yarn** (Classic & Berry)
- **Go Modules** (Golang)
- **pip** (Python)
- **Poetry** (Python)
- **uv** (Python)
- **Cargo** (Rust)

### How It Works

The tester uses **snapshot testing** (via [syrupy](https://github.com/syrupy-project/syrupy)) against a fixed backend dataset:

1. Clients send dependency manifests to the backend
2. Backend returns analysis results (vulnerability data, etc.)
3. Results are compared against stored snapshots
4. Any differences indicate either bugs or intentional changes that need review
5. Both Java and JavaScript clients are tested against the **same snapshots** to ensure consistency

## Structure

```
.
├── tests/
│   ├── client-testing/         # Client validation suite (default)
│   │   ├── src/tester/         # Test infrastructure
│   │   │   ├── models.py       # Data models (TestCase, AnalysisType, ClientType)
│   │   │   ├── config.py       # Configuration constants
│   │   │   ├── discovery.py    # Test case discovery logic
│   │   │   └── runner.py       # Client execution
│   │   ├── testfiles/          # Test data organized by ecosystem
│   │   │   ├── maven/
│   │   │   ├── npm/
│   │   │   ├── cargo/
│   │   │   ├── poetry/
│   │   │   ├── uv/
│   │   │   ├── license-detection/
│   │   │   └── ...
│   │   ├── __snapshots__/      # Syrupy snapshot files (committed to git)
│   │   ├── test_vulnerability_analysis.py
│   │   ├── test_workspace_analysis.py
│   │   ├── test_license_detection.py
│   │   ├── conftest.py
│   │   ├── pytest.ini
│   │   └── WORKSPACE_TESTING.md
│   │
│   └── license-testing/        # License API endpoint suite
│       ├── testfiles/          # Sample license files
│       ├── test_licenses.py
│       ├── test_licenses_integration.py
│       ├── test_licenses_files.py
│       └── conftest.py
│
├── deploy/                     # Container deployment files
│   ├── Dockerfile
│   ├── entrypoint.sh
│   ├── generate-lockfiles.sh
│   ├── generate-python-venvs.sh
│   └── generate-all.sh
├── infra/                      # Infrastructure helpers
│   ├── docker-compose.application.yml
│   └── values-importers.yaml
├── tools/                      # Developer utilities
│   └── echo_server.py          # HTTP echo server for debugging clients
├── conftest.py                 # Root pytest config (suite routing)
├── pytest.ini                  # Root pytest settings
├── manage-container.sh         # Container build/management script
├── run-in-container.sh         # Container test runner wrapper
└── README.md
```

## Usage

### Running Tests

#### Option 1: Using Container (Recommended)

The containerized approach provides a **self-contained environment** with:
- All package managers (Java, Node.js, Maven, Gradle, npm, pnpm, Yarn, Go, Python, Cargo)
- **Pre-built Trustify DA clients** (Java and JavaScript) from source

**First time setup:**
```bash
# Make scripts executable
chmod +x run-in-container.sh manage-container.sh

# Create .env file with required configuration
cp .env.example .env
# Edit .env and set at minimum:
#   GITHUB_TOKEN            - GitHub token for building Java client dependencies
#   TRUSTIFY_DA_BACKEND_URL - URL of the Trustify DA backend

# Build the container image (includes building clients from source)
./manage-container.sh build
```

**Run client tests (default):**
```bash
# Run all client tests
./run-in-container.sh

# Run with suite flag explicitly
./run-in-container.sh --suite client

# Test specific ecosystem
./run-in-container.sh --ecosystem maven

# Test specific client
./run-in-container.sh --client java

# Test multiple ecosystems
./run-in-container.sh --ecosystem maven --ecosystem npm
```

**Run license API tests:**
```bash
export TRUSTIFY_DA_BACKEND_URL=https://your-backend
./run-in-container.sh --suite license

# With pytest flags
./run-in-container.sh --suite license -v
./run-in-container.sh --suite license -m license_api
```

The wrapper script:
- Auto-detects Docker or Podman
- Builds the container image if needed (clones and builds clients from source)
- Mounts the appropriate testfiles directory into the container
- Mounts the `tests/client-testing/__snapshots__/` directory so snapshots persist to the host
- Passes all arguments through to pytest

**Optional: Override built-in clients**

To test locally-built clients instead of the built-in ones:

```bash
export TRUSTIFY_DA_JAVA_CLIENT=/path/to/custom-client.jar
export TRUSTIFY_DA_JS_CLIENT=/path/to/custom-js-client
./run-in-container.sh
```

#### Option 2: Direct Execution (Local)

Run tests directly on your host machine (requires all dependencies installed plus manually-built clients):

```bash
# Set client paths
export TRUSTIFY_DA_JAVA_CLIENT=/path/to/trustify-da-java-client.jar
export TRUSTIFY_DA_JS_CLIENT=/path/to/trustify-da-js-client

# Run all client tests
python -m pytest tests/client-testing/

# Test specific ecosystem
python -m pytest tests/client-testing/ --ecosystem maven

# Test specific client
python -m pytest tests/client-testing/ --client java

# Run license API tests
export TRUSTIFY_DA_BACKEND_URL=https://your-backend
python -m pytest tests/license-testing/
```

### Command-line Options

```
--suite TYPE                Choose test suite: client (default) or license
--testfiles-dir PATH        Path to testfiles directory
--java-client PATH          Path to Java client JAR
--js-client PATH            Path to JavaScript client
--ecosystem NAME            Test only specific ecosystem (can be repeated)
--client TYPE               Test only specific client: java or javascript (can be repeated)
--snapshot-update           Update snapshots with current client output (syrupy flag)
```

### Snapshot Testing Workflow

**Normal testing mode** - Compare against snapshots:
```bash
./run-in-container.sh
```

**Update snapshots** - Accept current outputs as the new expected values:
```bash
# Update all snapshots
./run-in-container.sh --snapshot-update

# Update snapshots for a specific ecosystem only, without deleting other ecosystems' snapshots
# Note: -n 1 is required to prevent syrupy from deleting unrelated snapshots
./run-in-container.sh --snapshot-update -n 1 --ecosystem maven
```

Snapshots are stored in `tests/client-testing/__snapshots__/`. This directory is mounted into the container so updates persist to the host and can be committed to git.

**Typical workflow when the backend changes:**
1. Run tests - review failures to verify changes are intentional
2. Update snapshots: `./run-in-container.sh --snapshot-update`
3. Re-run tests to verify all pass: `./run-in-container.sh`
4. Commit updated snapshots: `git add tests/client-testing/__snapshots__/ && git commit -m "Update snapshots for backend vX.Y.Z"`

### License Testing

The tester includes two types of license tests:

#### 1. License Snapshot Tests

License analysis tests run alongside vulnerability tests in `tests/client-testing/test_vulnerability_analysis.py`:

```bash
# Run all tests (includes license, component, stack, and batch)
./run-in-container.sh

# Run only license tests using pytest markers
./run-in-container.sh -m license

# Run license tests for specific ecosystem
./run-in-container.sh -m license --ecosystem maven

# Update only license snapshots
./run-in-container.sh -m license --snapshot-update
```

#### 2. License Detection Behavior Tests

Tests in `tests/client-testing/test_license_detection.py` validate license detection behavior:

```bash
# Run license detection tests
./run-in-container.sh -m license_detection

# Run for specific ecosystem
./run-in-container.sh -m license_detection -k maven
```

These tests verify:
- **Manifest license detection** - For ecosystems with license support (Maven, npm, Cargo)
- **LICENSE file fallback** - Automatic detection from LICENSE/LICENSE.md/LICENSE.txt
- **SPDX identification** - Detection of common licenses (MIT, Apache-2.0, GPL, etc.)
- **Mismatch detection** - When manifest and LICENSE file declare different licenses
- **Ecosystem-specific behavior** - Go, Gradle, Python always use LICENSE file

Test cases are in `tests/client-testing/testfiles/license-detection/` with scenarios for each detection mode.

#### 3. License API Tests

Tests in `tests/license-testing/` validate the backend's license API endpoints directly via HTTP (no clients needed):

```bash
export TRUSTIFY_DA_BACKEND_URL=https://your-backend
./run-in-container.sh --suite license
python -m pytest tests/license-testing/
```

Tests `/licenses`, `/licenses/{spdx}`, and `/licenses/identify` endpoints.

**Test markers:**
- `@pytest.mark.license` - License snapshot tests
- `@pytest.mark.license_detection` - License detection behavior tests
- `@pytest.mark.component` - Component vulnerability tests
- `@pytest.mark.stack` - Stack vulnerability tests

### Workspace / Monorepo Testing

Workspace tests cover JavaScript monorepos (npm/pnpm) and Cargo workspaces. See `tests/client-testing/WORKSPACE_TESTING.md` for full details.

```bash
# Run workspace tests
./run-in-container.sh --ecosystem npm --ecosystem pnpm

# Run only batch workspace tests
./run-in-container.sh -k batch
```

## Test Case Format

Each test case directory should contain a manifest file (e.g., `pom.xml`, `package.json`, `Cargo.toml`).

```
tests/client-testing/testfiles/
  maven/
    pom_deps_with_no_ignore/
      pom.xml
  npm/
    package_json_deps_without_exhortignore_object/
      package.json
  cargo/
    cargo_single_crate_no_ignore/
      Cargo.toml
      Cargo.lock
  poetry/
    poetry_deps_basic/
      pyproject.toml
      poetry.lock
```

## Container Architecture

The container is **fully self-contained** and builds the Trustify DA clients from source during image build:

```
Container Build Process:
1. Install dependencies (Java, Node.js, Maven, Gradle, Python, Go, Cargo, etc.)
2. Clone trustify-da-java-client repo -> build with Maven -> package JAR
3. Clone trustify-da-javascript-client repo -> build with npm -> install globally
4. Copy test framework code
5. Generate lock files for JS ecosystem test cases (npm, pnpm, yarn)
6. Generate Python virtual environments for pip/poetry/uv ecosystem test cases

Runtime Volume Mounts (client suite):
Host Machine                              Container
────────────────────────────────         ──────────
./tests/client-testing/testfiles/ ──────> /testfiles/
./tests/client-testing/__snapshots__/ ─> /app/tests/client-testing/__snapshots__/

Runtime Volume Mounts (license suite):
Host Machine                              Container
────────────────────────────────         ──────────
./tests/license-testing/testfiles/ ─────> /testfiles/

Built-in Clients:
/opt/clients/java-client.jar              (built from source)
/usr/local/bin/trustify-da-javascript-client  (built from source)
```

### Container Management

```bash
# Build the container
./manage-container.sh build

# Rebuild from scratch (removes old image first)
./manage-container.sh rebuild

# Build without cache
./manage-container.sh build --no-cache

# Remove the container image
./manage-container.sh clean

# Check container status
./manage-container.sh status
```

**Build-time customization:**

```bash
# Build with specific client versions/branches
docker build \
  --build-arg JAVA_CLIENT_BRANCH=develop \
  --build-arg JS_CLIENT_BRANCH=feature-xyz \
  -f deploy/Dockerfile \
  -t trustify-da-tester:custom .

# Build with GitHub token (for Java client Maven dependencies)
# Note: manage-container.sh automatically uses GITHUB_TOKEN from .env
docker build \
  --build-arg GITHUB_TOKEN=ghp_your_token_here \
  -f deploy/Dockerfile \
  -t trustify-da-tester:latest .
```

## Configuration

The project uses a `.env` file for configuration. Copy the example and edit it:

```bash
cp .env.example .env
```

The `.env` file is loaded automatically by both `run-in-container.sh` and `manage-container.sh`.

### Environment Variables

| Variable | Description |
|---|---|
| `GITHUB_TOKEN` | GitHub token with `read:packages` scope (required for building Java client) |
| `TRUSTIFY_DA_BACKEND_URL` | URL of the Trustify DA backend |
| `TRUSTIFY_DA_JAVA_CLIENT` | Path to Java client JAR (overrides built-in) |
| `TRUSTIFY_DA_JS_CLIENT` | Path to JavaScript client executable (overrides built-in) |

## Developer Tools

**`tools/echo_server.py`** — A simple HTTP echo server that logs all incoming requests to stdout. Useful for inspecting what the DA clients actually send to the backend:

```bash
python tools/echo_server.py
# Then point TRUSTIFY_DA_BACKEND_URL=http://localhost:8082 at it
```

**`infra/docker-compose.application.yml`** — Docker Compose file for running the full application stack (Trustify DA backend + dependencies) for integration testing.

## Claude Code Skills

If you're using [Claude Code](https://claude.com/claude-code), this repository includes custom skills to help with testing workflows:

- **`/create-test`** - Interactively create new test cases with proper structure
- **`/verify-tests`** - Validate existing test cases and find issues
- **`/review-snapshots`** - Analyze snapshot differences and decide whether to accept changes
- **`/validate-snapshot`** - Verify snapshot content matches manifest (checks dev deps excluded, ignore flags respected, cross-ecosystem consistency)

See [.claude/README.md](.claude/README.md) for details.

## Exit Codes

- `0` - All tests passed
- `1` - One or more tests failed
