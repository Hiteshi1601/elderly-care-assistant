# Elderly Care Assistant — ADK Agent

An intelligent, secure multi-agent concierge assistant designed for elderly care, helping patients and caregivers manage medication schedules, track doctor visits, and verify drug safety.

---

## Prerequisites

- **Python 3.11 or higher**
- **uv** (Python package manager)
- **Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey)

---

## Quick Start

1. Clone the repository:
   ```bash
   git clone <repo-url>
   cd elderly-care-assistant
   ```

2. Configure environment:
   ```bash
   cp .env.example .env
   # Open .env and add your GOOGLE_API_KEY
   ```

3. Setup environment:
   ```bash
   make install
   ```

4. Launch the ADK Developer Playground:
   ```bash
   make playground
   ```
   This will open the local testing UI at [http://localhost:18081](http://localhost:18081).

---

## Architecture Diagram

```mermaid
graph TD
    START --> Security[Security Checkpoint]
    Security -->|safe| Orchestrator[Caregiver Orchestrator]
    Security -->|flagged| SecurityEvent[Security Event Node]
    Orchestrator -->|needs_approval| Approval[Human Approval Node]
    Orchestrator -->|direct| Final[Final Output Node]
    Approval -->|unconditional| Final
    SecurityEvent -->|unconditional| Final
    
    subgraph Specialized Agents
        Orchestrator -.->|AgentTool| Med[Medication Manager Agent]
        Orchestrator -.->|AgentTool| Visit[Doctor Visit Agent]
    end
    
    subgraph MCP Server
        Med ===|Stdio| MCP[MCP Server Tools]
        Visit ===|Stdio| MCP
    end
```

---

## How to Run

- **Interactive UI Testing (Playground)**:
  ```bash
  make playground
  ```
  Launches the web UI for debugging sessions, tracking variables, and simulating human approvals.

- **FastAPI Backend Mode**:
  ```bash
  make run
  ```
  Runs the local agent web server backend (FastAPI) for event integration.

---

## Sample Test Cases

### Test Case 1: Check Active Medication Schedule
* **Input**: `What are my medications for today?`
* **Expected Output**: The agent routes to the `Medication Manager Agent` and returns the default scheduled medications (Aspirin at 8:00 AM, Metformin at 8:00 PM).
* **Check**: The playground UI events list shows the request moving successfully from the `security_checkpoint` (route: `safe`) to the `orchestrator`, which delegates to the `medication_agent` and routes directly to the `final_output` (route: `direct`).

### Test Case 2: Medication Interaction Alert (MCP)
* **Input**: `Is it safe to take Aspirin and Ibuprofen together?`
* **Expected Output**: The `Medication Manager Agent` calls the `check_drug_interaction` MCP tool and prints a moderate warning about increased risk of gastrointestinal bleeding.
* **Check**: The Traces panel in the playground shows the execution of `check_drug_interaction` tool from the local stdio MCP server.

### Test Case 3: Draft Scheduling & Caregiver Consent Check (HITL)
* **Input**: `Please schedule a new medication: Lipitor 10mg daily at 9 AM`
* **Expected Output**: The workflow drafts the addition in state, pauses execution, and requests caregiver confirmation:
  `Caregiver Alert: Do you approve adding medication Lipitor (10mg) at daily at 9 AM? (reply 'yes' or 'no')`
* **Check**: Upon entering `yes` in the UI chat, the playground resumes the session, invokes `human_approval` which adds the medication to the state database, and returns a confirmation message.

---

## Troubleshooting

1. **Error: "A node must have rerun_on_resume=True"**:
   * **Cause**: A node using `ctx.run_node` to schedule other nodes dynamically lacks the `rerun_on_resume=True` parameter.
   * **Fix**: Ensure the calling node decorator in `app/agent.py` is configured as `@node(rerun_on_resume=True)`.

2. **Error: "Got unexpected extra arguments" or Playground Port binding errors on Windows**:
   * **Cause**: Wildcard expansions (`*`) or Uvicorn hot-reload event loops conflict with stdio subprocess spawning.
   * **Fix**: Relaunch using the explicit path:
     `uv run adk web app --host 127.0.0.1 --port 18081 --reload_agents`

3. **Error: Stale code showing up in the playground (Windows)**:
   * **Cause**: Hot-reload is disabled/unavailable due to subprocess loops on Windows, keeping the old server process running in memory.
   * **Fix**: Force kill the processes on ports 18081 and 8090, then relaunch:
     ```powershell
     Get-Process -Id (Get-NetTCPConnection -LocalPort 18081, 8090 -ErrorAction SilentlyContinue).OwningProcess | Stop-Process -Force
     ```

## Assets

### Cover Page Banner
![Cover Page Banner](assets/cover_page_banner.png)

### Workflow Diagram
![Workflow Diagram](assets/architecture_diagram.png)

## Demo Script

The spoken presentation script is available in [DEMO_SCRIPT.txt](file:///c:/Users/DELL/adk-workspace/elderly-care-assistant/DEMO_SCRIPT.txt).

---

## Push to GitHub

1. Create a new repo at https://github.com/new
   - Name: elderly-care-assistant
   - Visibility: Public or Private
   - Do NOT initialize with README (you already have one)

2. In your terminal, navigate into your project folder:
   cd elderly-care-assistant
   git init
   git add .
   git commit -m "Initial commit: elderly-care-assistant ADK agent"
   git branch -M main
   git remote add origin https://github.com/<your-username>/elderly-care-assistant.git
   git push -u origin main

3. Verify .gitignore includes:
   .env          ← your API key — must NEVER be pushed
   .venv/
   __pycache__/
   *.pyc
   .adk/

⚠ NEVER push .env to GitHub. Your API key will be exposed publicly.
