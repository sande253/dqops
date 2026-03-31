import os
import time

try:
    import psycopg2  # type: ignore
except Exception:  # pragma: no cover - optional in local runs
    psycopg2 = None  # type: ignore


def _wait_for_pg(host: str, port: int, user: str, password: str, db: str, timeout: int = 60):
    start = time.time()
    while time.time() - start < timeout:
        try:
            conn = psycopg2.connect(host=host, port=port, user=user, password=password, dbname=db)
            conn.close()
            return True
        except Exception:
            time.sleep(1)
    return False


def test_pg_integration_run_checks(tmp_path):
    """Integration test using a local Postgres (if available).
    In CI, a postgres:14 service is provided. Locally, this test will skip if PG is not reachable.
    """
    host = os.environ.get("PGHOST", "127.0.0.1")
    port = int(os.environ.get("PGPORT", "5432"))
    user = os.environ.get("PGUSER", "postgres")
    password = os.environ.get("PGPASSWORD", "postgres")
    dbname = os.environ.get("PGDATABASE", "postgres")

    if psycopg2 is None or not _wait_for_pg(host, port, user, password, dbname, timeout=10):
        # Skip if Postgres not available
        return

    # Prepare table with one row
    conn = psycopg2.connect(host=host, port=port, user=user, password=password, dbname=dbname)
    with conn:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS public;")
            cur.execute("DROP TABLE IF EXISTS public.it_table;")
            cur.execute("CREATE TABLE public.it_table(id INT);")
            cur.execute("INSERT INTO public.it_table(id) VALUES (1);")
    conn.close()

    # Configure userhome and connections.yaml
    os.environ["DQOPS_USERHOME"] = str(tmp_path)
    (tmp_path / "checks").mkdir(parents=True, exist_ok=True)
    (tmp_path / "results").mkdir(parents=True, exist_ok=True)
    (tmp_path / "connections.yaml").write_text(
        f"""
connections:
  - name: ci_pg
    type: postgres
    host: {host}
    port: {port}
    database: {dbname}
    user: {user}
    password: {password}
""",
        encoding="utf-8",
    )

    # Import here to pick up env var for userhome
    from dqops_py import create_app

    app = create_app()
    c = app.test_client()
    payload = {
        "check_search_filters": {
            "connection": "ci_pg",
            "full_table_name": "public.it_table",
            "enabled": True,
        }
    }
    r = c.post("/api/v1/run_checks", json=payload)
    assert r.status_code == 200
    body = r.get_json()
    assert body.get("status") in ("succeeded",)
    assert body.get("result", {}).get("executed_checks", 0) >= 2
