import os
import time

try:
    import pymysql  # type: ignore
except Exception:  # pragma: no cover
    pymysql = None  # type: ignore


def _wait_for_mysql(host: str, port: int, user: str, password: str, timeout: int = 60):
    start = time.time()
    while time.time() - start < timeout:
        try:
            conn = pymysql.connect(host=host, port=port, user=user, password=password, database="mysql")
            conn.close()
            return True
        except Exception:
            time.sleep(1)
    return False


def test_mysql_integration_run_checks(tmp_path):
    host = os.environ.get("MYSQL_HOST", "127.0.0.1")
    port = int(os.environ.get("MYSQL_PORT", "3306"))
    user = os.environ.get("MYSQL_USER", "root")
    password = os.environ.get("MYSQL_PASSWORD", "root")
    database = os.environ.get("MYSQL_DATABASE", "ci")

    if pymysql is None or not _wait_for_mysql(host, port, user, password, timeout=15):
        return

    conn = pymysql.connect(host=host, port=port, user=user, password=password, database="mysql", autocommit=True)
    with conn.cursor() as cur:
        cur.execute("CREATE DATABASE IF NOT EXISTS ci")
    conn.close()

    conn = pymysql.connect(host=host, port=port, user=user, password=password, database=database, autocommit=True)
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS it_table")
        cur.execute("CREATE TABLE it_table(id INT)")
        cur.execute("INSERT INTO it_table(id) VALUES (1)")
    conn.close()

    os.environ["DQOPS_USERHOME"] = str(tmp_path)
    (tmp_path / "checks").mkdir(parents=True, exist_ok=True)
    (tmp_path / "results").mkdir(parents=True, exist_ok=True)
    (tmp_path / "connections.yaml").write_text(
        f"""
connections:
  - name: ci_mysql
    type: mysql
    host: {host}
    port: {port}
    database: {database}
    user: {user}
    password: {password}
""",
        encoding="utf-8",
    )

    from dqops_py import create_app

    app = create_app()
    c = app.test_client()
    payload = {
        "check_search_filters": {
            "connection": "ci_mysql",
            "full_table_name": f"{database}.it_table",
            "enabled": True,
        }
    }
    r = c.post("/api/v1/run_checks", json=payload)
    assert r.status_code == 200
    body = r.get_json()
    assert body.get("status") in ("succeeded",)
    assert body.get("result", {}).get("executed_checks", 0) >= 2
