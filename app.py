import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = os.getenv("DATABASE_PATH", str(BASE_DIR / "clientflow.db"))

@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_db():
    with db() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            company TEXT NOT NULL,
            email TEXT DEFAULT '',
            service TEXT DEFAULT 'General',
            status TEXT NOT NULL DEFAULT 'Onboarding',
            created_at TEXT NOT NULL
        )""")
        conn.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            due_date TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'To do',
            priority TEXT NOT NULL DEFAULT 'Medium',
            created_at TEXT NOT NULL,
            FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE CASCADE
        )""")

def rowdict(row):
    return dict(row) if row else None

def create_client_record(name, company, email="", service="General"):
    now = datetime.utcnow().isoformat(timespec="seconds")
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO clients(name,company,email,service,status,created_at) VALUES(?,?,?,?,?,?)",
            (name, company, email, service, "Onboarding", now)
        )
        cid = cur.lastrowid
        return rowdict(conn.execute("SELECT * FROM clients WHERE id=?", (cid,)).fetchone())

def add_task_record(client_id, title, due_date="", priority="Medium"):
    with db() as conn:
        if not conn.execute("SELECT id FROM clients WHERE id=?", (client_id,)).fetchone():
            raise ValueError(f"Client {client_id} was not found")
        cur = conn.execute(
            "INSERT INTO tasks(client_id,title,due_date,status,priority,created_at) VALUES(?,?,?,?,?,?)",
            (client_id, title, due_date, "To do", priority, datetime.utcnow().isoformat(timespec="seconds"))
        )
        return rowdict(conn.execute("SELECT * FROM tasks WHERE id=?", (cur.lastrowid,)).fetchone())

def list_client_records():
    with db() as conn:
        clients = conn.execute("SELECT * FROM clients ORDER BY id DESC").fetchall()
        result = []
        for c in clients:
            item = rowdict(c)
            item["tasks"] = [rowdict(t) for t in conn.execute(
                "SELECT * FROM tasks WHERE client_id=? ORDER BY id DESC", (c["id"],)
            ).fetchall()]
            result.append(item)
        return result

def update_task_record(task_id, status):
    allowed = {"To do", "In progress", "Done"}
    if status not in allowed:
        raise ValueError("Status must be To do, In progress, or Done")
    with db() as conn:
        cur = conn.execute("UPDATE tasks SET status=? WHERE id=?", (status, task_id))
        if cur.rowcount == 0:
            raise ValueError(f"Task {task_id} was not found")
        return rowdict(conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())

def update_client_status_record(client_id, status):
    allowed = {"Onboarding", "Active", "Paused", "Completed"}
    if status not in allowed:
        raise ValueError("Status must be Onboarding, Active, Paused, or Completed")
    with db() as conn:
        cur = conn.execute("UPDATE clients SET status=? WHERE id=?", (status, client_id))
        if cur.rowcount == 0:
            raise ValueError(f"Client {client_id} was not found")
        return rowdict(conn.execute("SELECT * FROM clients WHERE id=?", (client_id,)).fetchone())

# MCP: Claude uses these tools; the app itself contains no AI model/API.
mcp = FastMCP("ClientFlow")

@mcp.tool()
def create_client(name: str, company: str, email: str = "", service: str = "General") -> dict:
    """Create a client workspace in ClientFlow."""
    return create_client_record(name, company, email, service)

@mcp.tool()
def add_task(client_id: int, title: str, due_date: str = "", priority: str = "Medium") -> dict:
    """Add an onboarding or project task to an existing client workspace."""
    return add_task_record(client_id, title, due_date, priority)

@mcp.tool()
def list_clients() -> list:
    """List all client workspaces and their tasks."""
    return list_client_records()

@mcp.tool()
def update_task_status(task_id: int, status: str) -> dict:
    """Change a task status to To do, In progress, or Done."""
    return update_task_record(task_id, status)

@mcp.tool()
def update_client_status(client_id: int, status: str) -> dict:
    """Change a client status to Onboarding, Active, Paused, or Completed."""
    return update_client_status_record(client_id, status)

import contextlib

@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield

app = FastAPI(
    title="ClientFlow",
    version="1.0.0",
    lifespan=lifespan
)

init_db()
app.mount(
    "/mcp",
    mcp.streamable_http_app(
        streamable_http_path="/",
        transport_security=TransportSecuritySettings(
            allowed_hosts=[
                "clientflow-mcp-c1zj.onrender.com",
                "clientflow-mcp-c1zj.onrender.com:*",
            ],
            allowed_origins=["https://clientflow-mcp-c1zj.onrender.com"],
        ),
    ),
)

@app.get("/", response_class=HTMLResponse)
def home():
    return FileResponse(BASE_DIR / "static" / "index.html")

@app.get("/api/clients")
def get_clients():
    return list_client_records()

class ClientIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    company: str = Field(min_length=1, max_length=120)
    email: str = ""
    service: str = "General"

class TaskIn(BaseModel):
    client_id: int
    title: str = Field(min_length=1, max_length=160)
    due_date: str = ""
    priority: str = "Medium"

class TaskStatusIn(BaseModel):
    status: str

class ClientStatusIn(BaseModel):
    status: str

@app.post("/api/clients")
def post_client(data: ClientIn):
    return create_client_record(data.name, data.company, data.email, data.service)

@app.post("/api/tasks")
def post_task(data: TaskIn):
    try:
        return add_task_record(data.client_id, data.title, data.due_date, data.priority)
    except ValueError as e:
        raise HTTPException(404, str(e))

@app.patch("/api/tasks/{task_id}")
def patch_task(task_id: int, data: TaskStatusIn):
    try:
        return update_task_record(task_id, data.status)
    except ValueError as e:
        raise HTTPException(400, str(e))

@app.patch("/api/clients/{client_id}")
def patch_client(client_id: int, data: ClientStatusIn):
    try:
        return update_client_status_record(client_id, data.status)
    except ValueError as e:
        raise HTTPException(400, str(e))

@app.get("/health")
def health():
    return {"status": "ok", "service": "ClientFlow"}
