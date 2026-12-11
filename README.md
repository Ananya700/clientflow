# ClientFlow

A lightweight client onboarding and project workspace for small agencies. Claude connects through MCP and performs actions; ClientFlow stores, displays and lets people edit the resulting work. There are no AI API keys or AI model calls in this application.

## Features
- Create client workspaces
- Add tasks with due dates and priority
- Edit task and client statuses
- Dashboard counts for clients and tasks
- MCP tools: `create_client`, `add_task`, `list_clients`, `update_task_status`, `update_client_status`
- SQLite persistence

## Run locally
Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload
```

Open http://127.0.0.1:8000

## MCP endpoint
The Streamable HTTP MCP endpoint is mounted at:

`https://YOUR-DEPLOYED-DOMAIN/mcp`

In Claude, add a custom connector using the MCP URL. Exact availability and setup steps depend on the Claude plan/client. After connecting, try:
- "Create a client workspace for Maya at Brightside Studio, email maya@brightside.example, service Design."
- "Add a high-priority task to client 1 called Send the discovery questionnaire, due 2026-12-15."
- "List my ClientFlow clients."

## Deploy on Render
1. Push this folder to a GitHub repository.
2. In Render, create a new Blueprint and select that repository.
3. Render reads `render.yaml` and deploys the service.
4. Open the generated URL and check `/health`.
5. MCP URL is the generated URL plus `/mcp`.

Important: the included SQLite database is suitable for a demo, but free hosting filesystems may be ephemeral. For durable production data, attach a persistent disk or switch to a managed PostgreSQL database before onboarding paying customers.

## Demo checklist
- Open app and create a client manually.
- Connect Claude to the `/mcp` endpoint.
- Ask Claude to create a second client and add two tasks.
- Refresh the browser; confirm the new client and tasks persist.
- Change one task to Done in the dashboard.
- Record the 5-minute pitch only after the MCP demo works.
