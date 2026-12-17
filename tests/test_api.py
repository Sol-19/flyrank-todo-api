"""Same checks as the A1 curl commands, now run against SQLite.

Every test gets its own temporary tasks.db, so nothing touches your real one.
"""
import sqlite3

import pytest
from fastapi.testclient import TestClient

import db
from main import app


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "tasks.db"
    monkeypatch.setattr(db, "DB_PATH", str(path))
    return path


@pytest.fixture
def client(db_path):
    with TestClient(app) as c:
        yield c


def restart():
    """Simulate a server restart: a fresh app startup against the same file."""
    return TestClient(app)


# --- Stage 0: database + seed -------------------------------------------------

def test_database_file_is_created(db_path):
    assert not db_path.exists()
    with TestClient(app):
        pass
    assert db_path.exists()


def test_seed_runs_only_once(db_path):
    for _ in range(3):
        with restart():
            pass
    with restart() as c:
        assert len(c.get("/tasks").json()) == 3


# --- Stage 1: reads -----------------------------------------------------------

def test_list_tasks(client):
    r = client.get("/tasks")
    assert r.status_code == 200
    assert [t["id"] for t in r.json()] == [1, 2, 3]
    assert all(t["done"] is False for t in r.json())


def test_get_one_and_404(client):
    assert client.get("/tasks/1").json()["title"] == "Buy milk"
    r = client.get("/tasks/999")
    assert r.status_code == 404
    assert r.json() == {"error": "Task not found"}


# --- Stage 2: create ----------------------------------------------------------

def test_create_task_and_it_survives_restart(client):
    r = client.post("/tasks", json={"title": "Walk the dog"})
    assert r.status_code == 201
    assert r.json() == {"id": 4, "title": "Walk the dog", "done": False}

    with restart() as c:
        assert c.get("/tasks/4").json()["title"] == "Walk the dog"


@pytest.mark.parametrize("body", [{}, {"title": ""}, {"title": "   "}, {"title": 5}])
def test_create_rejects_bad_body(client, body):
    r = client.post("/tasks", json=body)
    assert r.status_code == 400
    assert "error" in r.json()


# --- Stage 3: update + delete -------------------------------------------------

def test_full_crud_cycle_across_restarts(client):
    task_id = client.post("/tasks", json={"title": "Temp"}).json()["id"]

    r = client.put(f"/tasks/{task_id}", json={"title": "Temp", "done": True})
    assert r.status_code == 200 and r.json()["done"] is True

    with restart() as c:
        assert c.get(f"/tasks/{task_id}").json()["done"] is True
        r = c.delete(f"/tasks/{task_id}")
        assert r.status_code == 204 and r.text == ""

    with restart() as c:
        assert c.get(f"/tasks/{task_id}").status_code == 404


def test_update_and_delete_errors(client):
    assert client.put("/tasks/999", json={"title": "x"}).status_code == 404
    assert client.put("/tasks/1", json={"title": ""}).status_code == 400
    assert client.delete("/tasks/999").status_code == 404


# --- Stage 4: one source of truth ---------------------------------------------

def test_change_made_directly_in_db_shows_in_api(client, db_path):
    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE tasks SET done = 1")
    assert all(t["done"] for t in client.get("/tasks").json())


# --- Safety: parameterized queries --------------------------------------------

def test_sql_injection_is_stored_as_plain_text(client):
    evil = "x'); DROP TABLE tasks; --"
    r = client.post("/tasks", json={"title": evil})
    assert r.status_code == 201 and r.json()["title"] == evil
    assert len(client.get("/tasks").json()) == 4


# --- Extras: search, filter, sort, stats --------------------------------------

def test_search_filter_sort(client):
    client.put("/tasks/1", json={"title": "Buy milk", "done": True})
    assert [t["id"] for t in client.get("/tasks?search=milk").json()] == [1]
    assert [t["id"] for t in client.get("/tasks?search=MILK").json()] == [1]
    assert [t["id"] for t in client.get("/tasks?done=true").json()] == [1]
    assert [t["id"] for t in client.get("/tasks?done=false").json()] == [2, 3]
    titles = [t["title"] for t in client.get("/tasks?sort=title").json()]
    assert titles == sorted(titles, key=str.lower)
    assert client.get("/tasks?sort=evil").status_code == 400


def test_search_wildcards_stay_parameterized(client):
    assert client.get("/tasks?search=' OR 1=1 --").json() == []


def test_stats(client):
    client.put("/tasks/2", json={"title": "Read the SQLite docs", "done": True})
    assert client.get("/stats").json() == {"total": 3, "done": 1, "pending": 2}
