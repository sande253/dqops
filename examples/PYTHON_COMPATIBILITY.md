# DQOps Examples — Python Compatible

> **Last Updated:** 2026-02-21  
> **Status:** All examples converted to Python USERHOME format

---

## Overview

The `examples/` directory contains demonstration scenarios for DQOps data quality capabilities. All examples are now **Python-compatible** and use the Python USERHOME format.

---

## Directory Structure

```
examples/
├── data-accuracy/           # Python USERHOME format
├── data-availability/       # Python USERHOME format  
├── data-catalog/            # Flask app (directly runnable)
├── data-completeness/       # Python USERHOME format
├── data-consistency/        # Python USERHOME format
├── data-quality-monitoring/ # Python USERHOME format
├── data-reasonability/      # Python USERHOME format
├── data-uniqueness/         # Python USERHOME format
├── data-validity/           # Python USERHOME format
├── incident-notification/   # Flask app (directly runnable)
└── schema/                  # Python USERHOME format
```

---

## Example Types

### 1. Flask Wrapper Examples — Directly Runnable

These are pure Python Flask applications:

#### Data Catalog Webhook Receiver
**Path:** `examples/data-catalog/data-catalog-wrapper-template/`

```bash
cd examples/data-catalog/data-catalog-wrapper-template
pip install -r requirements.txt
python app.py
```

#### Incident Notification Webhook Receiver
**Path:** `examples/incident-notification/incident-notification-wrapper-template/`

```bash
cd examples/incident-notification/incident-notification-wrapper-template
pip install -r requirements.txt
python app.py
```

### 2. Python USERHOME Examples

These examples use the Python USERHOME format with:
- `connections.yaml` - Database connections
- `policies/` - Table and column check policies
- `sources/` - Table-specific configurations
- `settings/` - Webhook and default settings

#### Using an Example

```bash
# Set the example as your USERHOME
export DQOPS_USERHOME=/path/to/examples/data-validity/detect-invalid-emails-bigquery

# Start DQOps server
cd dqops_py
python -m dqops_py.app

# Or run checks directly
dqops run-checks --connection invalid_email_count
```

---

## Example Categories

| Category | Description | Examples Count |
|----------|-------------|----------------|
| data-accuracy | Cross-table/column accuracy checks | 1+ |
| data-availability | Table availability monitoring | 2+ |
| data-catalog | Webhook integration with data catalogs | 1 (Flask) |
| data-completeness | Null value and empty table detection | 2+ |
| data-consistency | Value consistency checks | 2+ |
| data-quality-monitoring | Scheduled monitoring examples | 1+ |
| data-reasonability | Value reasonability checks | 2+ |
| data-uniqueness | Duplicate detection | 1+ |
| data-validity | Format validation (email, UUID, etc.) | 9+ |
| incident-notification | Webhook incident notifications | 1 (Flask) |
| schema | Schema change detection | 2+ |

---

## File Format Reference

### connections.yaml
```yaml
connections:
  - name: my_bigquery_connection
    type: bigquery
    project: my-gcp-project
    extra:
      bigquery:
        authentication_mode: google_application_credentials
```

### policies/table_policies.yaml
```yaml
policies:
  - name: Detect empty tables
    description: Alert when tables have zero rows
    checks:
      monitoring:
        volume:
          daily_row_count:
            error:
              min_count: 1
```

### sources/{connection}/{schema}/{table}.yaml
```yaml
connection: my_connection
schema: public
table: orders
checks:
  monitoring:
    nulls:
      daily_nulls_percent:
        warning:
          max_percent: 5.0
columns:
  email:
    checks:
      monitoring:
        validity:
          daily_invalid_email_percent:
            error:
              max_percent: 1.0
```

---

## Notes

- Original Java-format examples are archived in `dqops_java/examples/`
- The `convert_examples.py` tool can convert additional Java-format configurations
- All check types demonstrated in examples are supported by the Python engine

---

## Troubleshooting

### BigQuery Authentication
```bash
gcloud auth application-default login
export GOOGLE_APPLICATION_CREDENTIALS=~/.config/gcloud/application_default_credentials.json
```

### Missing Connection
Ensure `connections.yaml` exists in your USERHOME directory.

### Webhook Not Working
```bash
export DQOPS_WEBHOOK_URL=http://localhost:5000/webhook
```
