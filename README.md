# To-Do List API (FastAPI + SQLite)

A CRUD API for managing tasks, built with FastAPI. Week 2 kept the tasks in a Python list, so they vanished on every restart. Week 3 moves storage into a SQLite database (`tasks.db`). The endpoints and responses are exactly the same, but the data now survives a restart.

## Run it

```
pip install -r requirements.txt
uvicorn main:app --reload
```

That's the only setup. On first start the app creates `tasks.db`, creates the `tasks` table and seeds three example tasks. Open http://127.0.0.1:8000/docs to try it in Swagger UI.

Run the tests with `pytest`.

## Endpoints

| Method | Path | Success | Errors |
|---|---|---|---|
| `POST` | `/tasks` | `201` + the new task | `400` missing/empty title |
| `GET` | `/tasks` | `200` + list of tasks | |
| `GET` | `/tasks/{id}` | `200` + the task | `404` unknown id |
| `PUT` | `/tasks/{id}` | `200` + the updated task | `400` invalid body, `404` unknown id |
| `DELETE` | `/tasks/{id}` | `204`, empty body | `404` unknown id |
| `GET` | `/stats` | `200` + `{"total", "done", "pending"}` | |

Every error comes back as JSON, e.g. `{"error": "Task not found"}`.

`GET /tasks` also takes optional query parameters, all handled in SQL:

- `?search=milk` matches titles with `LIKE` (case-insensitive)
- `?done=true` / `?done=false` filters by status
- `?sort=title` sorts alphabetically (default is by id)

## Why SQLite

- **One file, zero setup.** The whole database is `tasks.db`. There's no server to install or run, and Python ships the `sqlite3` module.
- **It survives restarts.** Tasks are written to disk instead of living in the program's memory.
- **It's real SQL.** The same `SELECT` / `INSERT` / `UPDATE` / `DELETE` carry over to Postgres or MySQL later.

## Where the data lives

`tasks.db` sits next to `main.py` and is created automatically. It's in `.gitignore`, so every fresh clone starts with a clean database seeded with the same three tasks. The seed only runs when the table is empty, so restarting never duplicates them.

## How it's built

- `db.py` opens connections, creates the table and the index, and seeds the data.
- `main.py` holds the same five routes as Week 2. Only the code inside each route changed, from list operations to SQL.
- Every query uses `?` placeholders. User input is never glued into a SQL string. `tests/test_api.py` posts `x'); DROP TABLE tasks; --` as a title, and it is stored as plain text.
- The `with conn:` block wraps each request in a transaction. If anything fails halfway, nothing is saved. The seed's count check and three inserts are one transaction, so a crash can't leave a partial seed.
- `idx_tasks_done` is an index on `done`. It lets SQLite jump straight to matching rows for `?done=` instead of scanning the whole table.

## Proof the API didn't change

`tests/test_api.py` runs the Week 2 checks (status codes, response shapes, 404s) against the SQLite version, plus restart checks: create a task, restart the app, and it's still there. Each test uses its own temporary database.

The tests passing unchanged is the point. Clients see the same contract, so where the data is stored is just an implementation detail.

## SQL by hand

Opening `tasks.db` in [DB Browser for SQLite](https://sqlitebrowser.org/) shows the same rows the API serves:

![tasks.db open in DB Browser for SQLite](docs/db-browser.png)

The queries I ran are in [`sql/explore.sql`](sql/explore.sql). One example:

```sql
SELECT * FROM tasks WHERE done = 1;
```

This returned one row, `(1, Buy milk, 1)`, the only task I had marked done through `PUT /tasks/1`. Running `UPDATE tasks SET done = 1;` in DB Browser and then calling `GET /tasks` showed every task as done straight away, with no restart. The API and DB Browser read the same file, so there's no syncing.
