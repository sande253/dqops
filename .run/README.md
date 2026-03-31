# 🚀 PyCharm Run Configurations

<p align="center">
  <strong>Pre-configured run/debug configurations for DQOps Python</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/IDE-PyCharm-green?style=for-the-badge" alt="PyCharm">
  <img src="https://img.shields.io/badge/Configs-9-blue?style=for-the-badge" alt="Configs">
  <img src="https://img.shields.io/badge/Python-3.9+-yellow?style=for-the-badge" alt="Python">
</p>

---

## 🎯 How to Run

### ⚡ Quick Start (3 Steps)

```
1️⃣  Open project in PyCharm
2️⃣  Select configuration from toolbar dropdown
3️⃣  Click ▶️ Run (or press Shift + F10)
```

---

### 🖥️ Visual Guide

```
┌──────────────────────────────────────────────────────────────────────┐
│  File   Edit   View   Navigate   Code   Run   Tools   Window   Help  │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│      [ DQOps Server (Flask) ▼ ]      [ ▶️ ]      [ 🐞 ]              │
│                 ↑                       ↑           ↑                │
│          Select config              Run btn    Debug btn             │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

---

### 📖 Three Ways to Run

| Method | How To |
|:------:|--------|
| 🖱️ **Toolbar** | Select from dropdown → Click ▶️ Run |
| 📋 **Menu** | Run → Run... → Select configuration → Press Enter |
| ⌨️ **Keyboard** | `Alt + Shift + F10` → Select → Press Enter |

---

### ⌨️ Keyboard Shortcuts

| Action | Windows / Linux | Mac |
|:------:|:---------------:|:---:|
| ▶️ Run | `Shift + F10` | `Ctrl + R` |
| 🐞 Debug | `Shift + F9` | `Ctrl + D` |
| 📋 Run Popup | `Alt + Shift + F10` | `Ctrl + Alt + R` |
| 🔄 Rerun | `Ctrl + F5` | `Ctrl + R` |
| ⏹️ Stop | `Ctrl + F2` | `Cmd + F2` |

---

### 🌐 Example: Start the DQOps Server

**Step 1:** Select "DQOps Server (Flask)" from the dropdown

**Step 2:** Click ▶️ Run button

**Step 3:** Wait for the console output:

```
 * Serving Flask app 'dqops_py.app'
 * Debug mode: on
 * Running on http://0.0.0.0:8888
 * Restarting with stat
 * Debugger is active!
```

**Step 4:** Open your browser: **http://localhost:8888**

---

### 🐞 Debug Mode (with Breakpoints)

| Step | Action |
|:----:|--------|
| 1️⃣ | Click in the **left gutter** (line numbers) to set a breakpoint 🔴 |
| 2️⃣ | Select configuration from dropdown |
| 3️⃣ | Click 🐞 **Debug** button (or `Shift + F9`) |
| 4️⃣ | Code execution **pauses** at breakpoints |
| 5️⃣ | Use **Debug panel** to inspect variables, step through code |

**Debug Panel Controls:**

| Button | Action |
|:------:|--------|
| ▶️ Resume | Continue execution |
| ⏭️ Step Over | Execute current line |
| ⬇️ Step Into | Go inside function |
| ⬆️ Step Out | Exit current function |

---

### ❓ Troubleshooting

| Issue | Solution |
|-------|----------|
| 🔴 Configs not visible | Restart PyCharm |
| 🔴 Still not visible | **File** → **Reload All from Disk** (`Ctrl + Alt + Y`) |
| 🔴 Python not found | **File** → **Settings** → **Project** → **Python Interpreter** |
| 🔴 Module not found | Install dependencies: `pip install -r requirements.txt` |

---

## 📋 Available Configurations

| Configuration | Type | Description |
|:--------------|:----:|-------------|
| 🌐 **DQOps Server (Flask)** | Python | Development server with hot reload |
| ⚡ **DQOps Server (Uvicorn)** | Python | Production ASGI server |
| 💻 **DQOps CLI** | Python | Command-line interface |
| 🧪 **Run Tests (pytest)** | pytest | Run tests with coverage |
| ✅ **Run Checks (Example)** | Python | Example check execution |
| 📖 **Build Documentation (MkDocs)** | Python | Serve docs locally |
| 📄 **Generate OpenAPI Spec** | Python | Generate API specification |
| 🐳 **Docker Build** | Docker | Build Docker image |
| 🔍 **Syntax Check All** | Python | Validate Python syntax |

---

## 🌐 DQOps Server (Flask)

> Development server with Flask debug mode and hot reload.

| Setting | Value |
|---------|-------|
| **Port** | 8888 |
| **URL** | http://localhost:8888 |
| **Debug Mode** | ✅ Enabled |
| **Hot Reload** | ✅ Enabled |

**Environment Variables:**
```
DQOPS_PORT=8888
DQOPS_HOST=0.0.0.0
FLASK_ENV=development
FLASK_DEBUG=1
```

---

## ⚡ DQOps Server (Uvicorn)

> Production-ready ASGI server with auto-reload.

| Setting | Value |
|---------|-------|
| **Port** | 8888 |
| **URL** | http://localhost:8888 |
| **Workers** | Auto |
| **Reload** | ✅ Enabled |

**Command:**
```bash
uvicorn dqops_py.src.dqops_py.asgi:app --host 0.0.0.0 --port 8888 --reload
```

---

## 💻 DQOps CLI

> Interactive command-line interface.

**Default:** Shows help

**Edit Parameters for other commands:**
```bash
# List connections
list-connections

# Run checks
run-checks --connection mydb --table public.users

# Compute statistics
compute-stats --connection mydb
```

---

## 🧪 Run Tests (pytest)

> Run test suite with coverage reporting.

| Setting | Value |
|---------|-------|
| **Target** | `dqops_py/tests/` |
| **Coverage** | ✅ Enabled |
| **Threshold** | 80% |

**Args:**
```
--cov=src/dqops_py --cov-report=term-missing -v
```

---

## ✅ Run Checks (Example)

> Example configuration to run data quality checks.

**Default Parameters:**
```bash
run-checks --connection sample_postgres --table public.test_table
```

💡 **Tip:** Edit parameters for your own connection.

---

## 📖 Build Documentation (MkDocs)

> Serve documentation locally with live reload.

| Setting | Value |
|---------|-------|
| **Port** | 8000 |
| **URL** | http://localhost:8000 |
| **Live Reload** | ✅ Enabled |

---

## 📄 Generate OpenAPI Spec

> Generate OpenAPI 3.0 specification file.

**Output:** `openapi.json`

**Command:**
```bash
openapi-generate --output openapi.json
```

---

## 🐳 Docker Build

> Build Docker image using project Dockerfile.

**Image Tag:** `dqops:latest`

**Equivalent Command:**
```bash
docker build -t dqops:latest .
```

---

## 🔍 Syntax Check All

> Run Python syntax check on all source files.

**Script:** `dqops_py/dev_tools/syntax_check_all.py`

**Checks:**
- `dqops_py/src/`
- `dqops_py/tests/`
- `distribution/python/`

---

## ⚙️ Common Environment Variables

All Python configurations include:

| Variable | Value |
|----------|-------|
| `DQOPS_HOME` | `$PROJECT_DIR$/home` |
| `DQOPS_USERHOME` | `$PROJECT_DIR$/userhome` |
| `PYTHONPATH` | `$PROJECT_DIR$/dqops_py/src` |

---

## ✏️ Editing Configurations

To modify a configuration:

1. Click dropdown → **Edit Configurations...**
2. Select the configuration to edit
3. Modify:
   - 📜 Script path
   - 📝 Parameters
   - 🌍 Environment variables
   - 📁 Working directory
4. Click **OK** to save

---

## ➕ Creating New Configurations

1. **Run** → **Edit Configurations...**
2. Click **+** (Add New)
3. Select **Python**
4. Configure:
   - **Name:** Your config name
   - **Script:** Path to Python file
   - **Parameters:** Command line args
   - **Environment:** Add variables
   - **Working directory:** Set path
5. Click **OK**

---

<p align="center">
  <sub>🚀 PyCharm Run Configurations • DQOps Python • February 2026</sub>
</p>

