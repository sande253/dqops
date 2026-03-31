# DQOps — Java Implementation (Archived)

> **Status: ARCHIVED** — This directory contains the original Java/Spring Boot/Maven implementation of DQOps.
> It is retained for reference purposes only. The active implementation is the Python stack in `../dqops_py/`.

## Why Archived?

The project has been fully migrated to a Python-native stack:
- **Web framework**: Flask 3 → FastAPI (in progress)
- **Connectors**: JDBC (25+ DBs) → Python-native drivers (19 DBs)
- **Rule engine**: Jython → Pure Python YAML rules
- **Scheduler**: Spring Scheduler → APScheduler
- **CLI**: Spring Shell → Typer
- **Storage**: DuckDB (JDBC) → SQLite/DuckDB Python
- **Packaging**: ZIP + JRE → Python wheel / Docker `python:3.12-slim`

## Contents

| Path | Description |
|------|-------------|
| `src/main/java/com/dqops/` | Java source (Spring Boot, 35 REST controllers) |
| `src/main/resources/` | Application config, YAML templates |
| `src/test/` | JUnit tests |
| `sampledata/` | Sample data files |
| `root_pom.xml` | Root Maven POM |
| `mvnw.cmd` / `mvnw.sh` | Maven wrapper scripts |

## Building (if needed for reference)

```bash
# From this directory
mvnw.cmd package -DskipTests   # Windows
./mvnw.sh package -DskipTests  # Linux/Mac
```

## Migration Status

See `../consolidated.md` for the full migration gap analysis and roadmap.
The Python implementation now covers ~90%+ of Java functionality.

