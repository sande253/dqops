from dqops_py import create_app


def test_connections_crud():
    app = create_app()
    c = app.test_client()
    # create
    r = c.post('/api/v1/connections', json={"name": "t1", "type": "postgres", "host": "localhost"})
    assert r.status_code in (200, 201)
    # list and check
    r = c.get('/api/v1/connections')
    assert r.status_code == 200
    items = r.get_json().get('items', [])
    assert any(it.get('name') == 't1' for it in items)
    # delete
    r = c.delete('/api/v1/connections/t1')
    assert r.status_code == 200


def test_schedules_crud():
    app = create_app()
    c = app.test_client()
    # add
    r = c.post('/api/v1/schedules', json={"connection": "sample_postgres", "table": "public.t", "cron": "*/5 * * * *"})
    assert r.status_code in (200, 201)
    # list
    r = c.get('/api/v1/schedules')
    assert r.status_code == 200


def test_definitions_crud():
    app = create_app()
    c = app.test_client()
    # save
    r = c.post('/api/v1/definitions/demo.yaml', json={"data": {"checks": ["availability.table_exists"]}})
    assert r.status_code in (200, 201)
    # get
    r = c.get('/api/v1/definitions/demo.yaml')
    assert r.status_code == 200
    data = r.get_json()
    assert 'data' in data
    # delete
    r = c.delete('/api/v1/definitions/demo.yaml')
    assert r.status_code == 200
