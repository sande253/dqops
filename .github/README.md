# 🔧 GitHub Configuration

<p align="center">
  <strong>GitHub Actions workflows and settings for DQOps Python</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/CI-GitHub_Actions-blue?style=for-the-badge" alt="GitHub Actions">
  <img src="https://img.shields.io/badge/Workflows-3-green?style=for-the-badge" alt="Workflows">
  <img src="https://img.shields.io/badge/Python-3.9+-yellow?style=for-the-badge" alt="Python">
</p>

---

## 📁 Directory Contents

| File | Purpose |
|------|---------|
| `copilot-instructions.md` | GitHub Copilot coding guidelines |
| `workflows/ci.yml` | CI pipeline (lint, test, build) |
| `workflows/release.yml` | Release pipeline (PyPI, Docker) |
| `workflows/develop.yml` | Develop branch builds |

---

## 🔄 Workflows

### 1️⃣ CI (`ci.yml`)

> Runs on every push and pull request to `main`, `master`, `develop`

| Job | Description |
|-----|-------------|
| 🔍 **lint** | Black formatting, Ruff linting, mypy type check |
| 🧪 **test** | pytest on Python 3.9, 3.10, 3.11, 3.12 |
| 🔗 **integration-test** | Tests with PostgreSQL and MySQL |
| 🐳 **docker-build** | Build Docker image |
| ✅ **syntax-check** | Validate Python syntax |

**Triggers:**
```yaml
on:
  push:
    branches: [ main, master, develop ]
  pull_request:
    branches: [ main, master, develop ]
```

---

### 2️⃣ Release (`release.yml`)

> Runs on version tags (`v*.*.*`) and releases

| Job | Description |
|-----|-------------|
| 📦 **build** | Build Python package |
| 🧪 **publish-test-pypi** | Publish to Test PyPI |
| 🚀 **publish-pypi** | Publish to PyPI |
| 🐳 **docker-publish** | Push to Docker Hub |
| 📝 **github-release** | Create GitHub Release |

**Triggers:**
```yaml
on:
  push:
    tags:
      - 'v*.*.*'
  release:
    types: [published]
```

**Required Secrets:**
- `DOCKERHUB_USERNAME`
- `DOCKERHUB_TOKEN`
- PyPI trusted publishing (OIDC)

---

### 3️⃣ Develop (`develop.yml`)

> Runs on pushes to `develop` branch

| Job | Description |
|-----|-------------|
| 🔨 **build-test** | Build and test |
| 🐳 **docker-develop** | Push `develop` Docker tag |
| 📚 **docs** | Build MkDocs documentation |

---

## 🤖 GitHub Copilot Instructions

The `copilot-instructions.md` file provides coding guidelines for GitHub Copilot:

- **Tech stack:** Flask, FastAPI, SQLModel, Typer
- **Style:** Black formatter, Ruff linter, 100 char lines
- **Type hints:** Required everywhere
- **Docstrings:** Google style
- **Testing:** pytest with 80%+ coverage

---

## 🔐 Required Secrets

To enable all workflows, configure these repository secrets:

| Secret | Purpose |
|--------|---------|
| `DOCKERHUB_USERNAME` | Docker Hub username |
| `DOCKERHUB_TOKEN` | Docker Hub access token |

### PyPI Publishing

This project uses **trusted publishing** (OIDC) for PyPI. Configure in:
- PyPI: Settings → Publishing → Add GitHub
- Test PyPI: Same configuration

---

## 📊 Status Badges

Add these to your README:

```markdown
[![CI](https://github.com/dqops/dqo/actions/workflows/ci.yml/badge.svg)](https://github.com/dqops/dqo/actions/workflows/ci.yml)
[![Release](https://github.com/dqops/dqo/actions/workflows/release.yml/badge.svg)](https://github.com/dqops/dqo/actions/workflows/release.yml)
```

---

## 🚀 Manual Workflow Triggers

You can manually trigger workflows from the GitHub Actions tab:

1. Go to **Actions** tab
2. Select workflow
3. Click **Run workflow**
4. Select branch
5. Click **Run workflow**

---

## 🔧 Local Testing

Test workflows locally using [act](https://github.com/nektos/act):

```bash
# Install act
brew install act  # macOS
choco install act-cli  # Windows

# Run CI workflow
act -j lint
act -j test

# List all jobs
act -l
```

---

<p align="center">
  <sub>🔧 GitHub Configuration • DQOps Python • February 2026</sub>
</p>

