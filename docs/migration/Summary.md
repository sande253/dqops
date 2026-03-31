- The two Python Flask “wrapper” examples under `examples/*-wrapper-template` are compatible with the current Python stack and run as-is after installing the bundled Python client.
- The many scenario folders that contain only YAML templates (e.g., `patterns/*.dqotablepattern.yaml`, `settings/defaultwebhooks.dqowebhooks.yaml`) are conceptually compatible (the checks and features they showcase exist in the Python engine), but their files are in the legacy Java DQOps layout and are not auto-loaded by the Python implementation. They require light adaptation to the Python USERHOME layout or use of the provided REST/CLI.

Below are details and exact steps.

---

### 1) Flask examples — fully compatible and runnable

These two are pure Python Flask apps that receive webhooks from DQOps and forward data to external systems. They import `dqops.client` (bundled in this repo under `distribution/python/dqops`).

- Data Catalog Webhook receiver
  - Path: `examples/data-catalog/data-catalog-wrapper-template`
  - Code: `app.py` imports `flask` and `dqops.client.models.TableCurrentDataQualityStatusModel`
  - Run steps:
    1) Install the DQOps Python client locally: `pip install -e distribution/python`
    2) Ensure Flask is installed (it is listed in the root `requirements.txt`): `pip install -r requirements.txt`
    3) Start the example: `python examples/data-catalog/data-catalog-wrapper-template/app.py`
    4) Configure DQOps Python to POST webhooks to it (see “Webhooks” below).

- Incident Notification Webhook receiver
  - Path: `examples/incident-notification/incident-notification-wrapper-template`
  - Code: `app.py` + `incident_notification_message.py` (uses `attrs` and `dqops.client.models.IncidentStatus`)
  - Run steps are the same as above. If your environment misses `attrs`, install it (`pip install attrs`), though it is normally pulled in by the generated client.

Webhooks configuration from DQOps Python:
- Quick way (env var): set `DQOPS_WEBHOOK_URL=http://localhost:5000/pushtocatalog` for the Data Catalog example, or `DQOPS_WEBHOOK_URL=http://localhost:5000/pushnotification` for the Incident example, then run checks.
- Or via REST defaults: `POST /api/v1/defaults/webhooks` with a JSON body like:
  ```json
  {
    "webhook_url": "http://localhost:5000/pushtocatalog",
    "min_severity": "warning"
  }
  ```

Note on payload shape:
- The Python server’s generic webhook payload (from `services/notifications.py`) is a concise summary (`dqops.checks_completed` with counts and highest severity). If your wrapper expects the full `TableCurrentDataQualityStatusModel`, use the client to pull that model on demand via the client op `get_table_data_quality_status` after receiving the webhook, or switch the wrapper to consume the summary payload. Both approaches work with the current stack.

---

### 2) YAML-only examples — content compatible, need light adaptation

Many examples under `examples/**` demonstrate configurations using legacy Java-style YAML files:
- Table patterns: `patterns/*.dqotablepattern.yaml`
- Default webhooks: `settings/defaultwebhooks.dqowebhooks.yaml`

The underlying capabilities are implemented in Python (checks, policies, scheduling, notifications), but the Python implementation reads a different USERHOME layout (see `dqops_py/src/dqops_py/services/definitions_loader.py`). Here is how to adapt:

- Webhooks defaults
  - Java file: `settings/defaultwebhooks.dqowebhooks.yaml`
  - Python replacement: store defaults in `USERHOME/settings/defaults.yaml` under `webhooks`, or set `DQOPS_WEBHOOK_URL` env var, or use the REST endpoint `POST /api/v1/defaults/webhooks` (see snippet above).

- Table “patterns” (default table checks, daily row change, etc.)
  - Java files: `patterns/*.dqotablepattern.yaml` (e.g., day-to-day volume change)
  - Python options:
    - Define and run equivalent checks directly via CLI/API on target tables:
      - Example: `dqops run_checks --connection mydb --table public.orders --checks change.row_count_change_percent`
    - Or create policy/definitions in Python USERHOME:
      - Use Policies REST (as exposed in Flask blueprints) to persist table/column policies under `USERHOME/policies/` (Python uses simple YAMLs there; see `DefinitionsLoader.save_policy`).
      - Alternatively, save per-table specs at `USERHOME/sources/<connection>/<schema>/<table>.yaml` and attach check lists/rules there (the loader reads from this path).

- Scheduling examples
  - Python supports `USERHOME/schedules.yaml` out-of-the-box and APScheduler at runtime. Use format:
    ```yaml
    schedules:
      - connection: mydb
        table: public.orders
        # column: optional
        cron: "0 2 * * *"   # daily at 02:00
    ```
  - Manage via CLI too: `dqops add-schedule` and `dqops list-schedules` (and DB-backed schedules: `list-schedules-db`, etc.).

- BigQuery-specific examples
  - Supported by the Python connector; install extras: `pip install -e ".[bigquery]"` or `pip install google-cloud-bigquery`
  - Configure credentials (`credentials_path` in `connections.yaml` or `GOOGLE_APPLICATION_CREDENTIALS`).

What you do NOT need to change:
- The checks these examples showcase are present in the Python engine, e.g.:
  - `change.row_count_change_percent` (row-count volatility)
  - `validity.regex_invalid_percent` (e.g., invalid email patterns)
  - `consistency.accepted_values_in_set`
  - `uniqueness.duplicates_percent`, `nullness.null_percent`, etc.

---

### 3) Quick compatibility matrix

- Flask wrapper templates (2) → Compatible
  - Just install `distribution/python` and run; point `DQOPS_WEBHOOK_URL` to the example app.
- YAML-based scenario folders (many) → Conceptually compatible; require adaptation
  - Replace/convert Java file names into Python USERHOME structure or configure via REST/CLI.
  - Webhooks: move to `settings/defaults.yaml` or use API/env var.
  - Patterns: define checks/policies in USERHOME or run directly via CLI/API against real tables.
- Connectors referenced by examples → Compatible
  - All listed connectors (incl. BigQuery) exist; install optional drivers/extras where noted.

---

### 4) Minimal “getting it to work” checklist per example

1) Ensure the server is running (Flask):
   - `dqops runserver --port 8888` (or `python -m flask --app dqops_py.src.dqops_py.app:create_app run --port 8888`)
2) Configure a connection in `USERHOME/connections.yaml` (e.g., `bigquery`/`postgres`).
3) For YAML-only examples, translate their intent:
   - Webhooks → `POST /api/v1/defaults/webhooks` or set `DQOPS_WEBHOOK_URL`.
   - Patterns → run equivalent checks via CLI/API, or define policies/specs under `USERHOME/policies` / `USERHOME/sources/...`.
4) For webhook receiver examples, start the example Flask app(s) and set the DQOps webhook URL to their endpoint.
5) Run checks: `dqops run_checks --connection mydb --table public.orders` (add `--checks ...` as needed).

---

### Conclusion
- All examples are usable with the current Python implementation:
  - The Flask webhook wrappers are directly runnable.
  - The YAML configuration templates demonstrate scenarios fully supported by the Python engine, but they use legacy Java file naming/locations; adapt them to the Python USERHOME format or configure via the provided REST/CLI. I’ve provided exact mapping and steps above.
- If you prefer, I can supply a small converter script to translate `*.dqotablepattern.yaml` and `defaultwebhooks.dqowebhooks.yaml` into the Python USERHOME equivalents to make these examples drop-in on the Python stack.