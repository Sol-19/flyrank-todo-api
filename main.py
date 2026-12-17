from contextlib import asynccontextmanager
from typing import Annotated, Literal, Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints
from starlette.exceptions import HTTPException as StarletteHTTPException

from db import get_connection, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(lifespan=lifespan)


class TaskIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    done: bool = False


def row_to_task(row):
    # SQLite stores done as 0/1, the API speaks true/false
    return {"id": row["id"], "title": row["title"], "done": bool(row["done"])}


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = first["loc"][-1] if first.get("loc") else "body"
    return JSONResponse(status_code=400, content={"error": f"{field}: {first['msg']}"})


@app.get("/")
def root():
    return {"message": "hello"}


@app.post("/tasks", status_code=201)
def create_task(task: TaskIn):
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO tasks (title, done) VALUES (?, ?)",
            (task.title, int(task.done)),
        )
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return row_to_task(row)


# ORDER BY can't take a ? placeholder, so the column comes from this fixed map, never from user text
SORT_COLUMNS = {"id": "id", "title": "title COLLATE NOCASE"}


@app.get("/tasks")
def list_tasks(
    search: Optional[str] = None,
    done: Optional[bool] = None,
    sort: Literal["id", "title"] = "id",
):
    query = "SELECT * FROM tasks"
    conditions, params = [], []
    if search:
        conditions.append("title LIKE ?")
        params.append(f"%{search}%")
    if done is not None:
        conditions.append("done = ?")
        params.append(int(done))
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += f" ORDER BY {SORT_COLUMNS[sort]}"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [row_to_task(row) for row in rows]


@app.get("/stats")
def stats():
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS total, COALESCE(SUM(done), 0) AS done FROM tasks"
        ).fetchone()
    return {"total": row["total"], "done": row["done"], "pending": row["total"] - row["done"]}


@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return row_to_task(row)


@app.put("/tasks/{task_id}")
def update_task(task_id: int, updated: TaskIn):
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE tasks SET title = ?, done = ? WHERE id = ?",
            (updated.title, int(updated.done), task_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found")
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return row_to_task(row)


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int):
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Task not found")
    return Response(status_code=204)
