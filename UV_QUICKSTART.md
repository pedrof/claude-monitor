# uv Quick Start Guide for Claude Monitor

This project uses modern Python packaging with `pyproject.toml` and is fully compatible with `uv`, the blazing-fast Python package manager.

## Installation

### Install uv

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## Development Workflow

### Initial Setup

```bash
# Create virtual environment
uv venv

# Activate it
source .venv/bin/activate  # Linux/Mac
# or
.venv\Scripts\activate     # Windows

# Install package in editable mode with dev dependencies
uv pip install -e ".[dev]"
```

### Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=claude_monitor --cov-report=term-missing

# Run specific test file
pytest tests/test_config.py -v

# Run tests in watch mode (requires pytest-watch)
uv pip install pytest-watch
ptw
```

### Adding Dependencies

To add a new dependency, edit `pyproject.toml`:

```toml
[project]
dependencies = [
    "pyyaml>=6.0",
    "requests>=2.31.0",
    "new-package>=1.0.0",  # Add here
]
```

Then reinstall:

```bash
uv pip install -e ".[dev]"
```

### Building and Installing

```bash
# Build distribution packages
uv pip install build
python -m build

# Install system-wide (requires sudo)
sudo uv pip install --system .

# Uninstall system-wide
sudo uv pip uninstall --system claude-monitor
```

## Common Commands

```bash
# List installed packages
uv pip list

# Show package info
uv pip show claude-monitor

# Freeze dependencies (for requirements.txt)
uv pip freeze

# Sync environment with pyproject.toml
uv pip sync

# Check for outdated packages
uv pip list --outdated
```

## Why uv?

- **Fast**: 10-100x faster than pip
- **Modern**: Built for modern Python packaging standards
- **Reliable**: Deterministic dependency resolution
- **Compatible**: Works with existing pip/virtualenv workflows

## Comparison: uv vs pip

| Task | uv | pip |
|------|-----|-----|
| Create venv | `uv venv` | `python -m venv venv` |
| Install package | `uv pip install pkg` | `pip install pkg` |
| Install editable | `uv pip install -e .` | `pip install -e .` |
| Install from pyproject.toml | `uv pip install -e ".[dev]"` | `pip install -e ".[dev]"` |
| System-wide install | `uv pip install --system .` | `pip install .` (as root) |

## Troubleshooting

### "No virtual environment found"

```bash
# Create one first
uv venv

# Or use --system flag for system-wide operations
sudo uv pip install --system .
```

### Package not found after install

```bash
# Make sure venv is activated
source .venv/bin/activate

# Or use the full path
.venv/bin/claude-monitor --help
```

### Permission denied

```bash
# For system-wide installation, use sudo
sudo uv pip install --system .

# For user installation, activate venv first
source .venv/bin/activate
uv pip install -e .
```

## Resources

- [uv documentation](https://github.com/astral-sh/uv)
- [pyproject.toml spec (PEP 621)](https://peps.python.org/pep-0621/)
- [Python Packaging Guide](https://packaging.python.org/)
