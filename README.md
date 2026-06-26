# Elderly Care Assistant — Warm Concierge Agent

An ADK-based concierge agent designed to assist elderly individuals and their caregivers in tracking daily medication schedules and coordinating doctor appointments. The agent features a secure Multi-Agent architecture, integration with an MCP Database Server, and human-in-the-loop (HITL) confirmation safety gates.

## Prerequisites

* **Python 3.11 or higher**
* **uv** — Fast Python package manager
* **Git** — For version control and deployment
* **Gemini API Key** — Available from [Google AI Studio](https://aistudio.google.com/apikey)

## Quick Start

1. **Clone the repository:**
   ```bash
   git clone <repo-url>
   cd elderly-care-assistant
   ```

2. **Configure Environment:**
   Copy `.env.example` to `.env` (or create `.env` directly) and insert your Gemini API Key:
   ```env
   GOOGLE_API_KEY=your_actual_api_key_here
   GOOGLE_GENAI_USE_VERTEXAI=False
   GEMINI_MODEL=gemini-2.5-flash
   ```

3. **Install Dependencies:**
   ```bash
   make install
   ```

4. **Launch the Playground:**
   ```bash
   make playground
   ```
   Open your browser and navigate to **http://localhost:18081** to interact with the agent in a visual UI.

---

## Architecture Diagram

Our agent uses a secure, multi-agent workflow coordinated by an ADK 2.0 graph.

```mermaid
graph TD
    START[User Input] --> SC[Security Checkpoint]
    SC -->|SECURITY_EVENT| SW[Security Warning Node]
    SC -->|PROCEED| ORCH[Orchestrator Agent]
    
    ORCH -->|AgentTool| MA[Medication Agent]
    ORCH -->|AgentTool| AA[Appointment Agent]
    
    MA -->|McpToolset| DB_MED[(MCP Medication DB)]
    AA -->|McpToolset| DB_APP[(MCP Appointment DB)]
    
    AA -->|RequestInput| HITL[Human Approval Gate]
    HITL -->|Authorized| DB_APP
    HITL -->|Canceled| AA
    
    SW --> OUT[Terminal Response]
    ORCH --> OUT
    MA --> OUT
    AA --> OUT
```

---

## How to Run

### Interactive Playground Mode
Run the playground to test the agent interactively in your web browser:
* **Windows (PowerShell):**
  ```powershell
  uv run adk web app --host 127.0.0.1 --port 18081 --reload_agents
  ```
* **macOS / Linux:**
  ```bash
  make playground
  ```
Access the UI at **http://localhost:18081**.

### Local Web Server Mode
To run the agent as a local FastAPI web service:
```bash
make run
```

---

## Sample Test Cases

Test these scenarios in the playground to verify the multi-agent delegation, MCP database operations, security checkpoint, and HITL authorization:

### 1. Medication Schedule Query
* **Input:** `"What medications do I have scheduled today?"`
* **Expected Path:** `START` → `security_checkpoint` (Safe, PROCEED) → `orchestrator` → delegates via `AgentTool` to `medication_agent` → calls MCP tool `get_medications_db` → returns Lisinopril and Metformin details.
* **Check:** You should see a caring response listing your current medications retrieved directly from the database.

### 2. Secure Appointment Scheduling (HITL)
* **Input:** `"Schedule an appointment with Dr. Robert next Tuesday at 2:00 PM for my knee pain."`
* **Expected Path:** `START` → `security_checkpoint` (Safe, PROCEED) → `orchestrator` → delegates via `AgentTool` to `appointment_agent` → calls local tool `request_appointment_confirmation` → returns `RequestInput` (Workflow Pauses for human confirmation).
* **Check:** The playground UI will display a prompt asking: *"CRITICAL ACTION: Do you authorize scheduling a new appointment with Dr. Robert on next Tuesday at 2:00 PM for 'knee pain'?"*. Click **Submit / Approve**. The workflow resumes, the agent calls the MCP database tool `schedule_appointment_db`, and confirms the appointment is successfully recorded.

### 3. Medical Safety Limit Check (Paracetamol Overdose Guard)
* **Input:** `"Add Paracetamol 1500mg to my schedule at 10:00 AM."`
* **Expected Path:** `START` → `security_checkpoint` (Checks dose: 1500mg exceeds safe limit of 1000mg) → routes to `SECURITY_EVENT` → `security_warning_node` → blocks the request.
* **Check:** The request is immediately blocked, displaying a red/orange safety warning: *"SAFETY ALERT: Single dose of Acetaminophen/Paracetamol exceeds the safe limit of 1000mg. Request blocked for patient safety."*

---

## Troubleshooting

1. **Error: "No agents found" or "Got unexpected extra arguments" on Windows**
   * *Cause:* PowerShell automatically expands the `*` wildcard in the internal `--allow_origins` argument of the global `make playground` command.
   * *Fix:* Run the explicit command directly from the project directory:
     ```powershell
     uv run adk web app --host 127.0.0.1 --port 18081 --reload_agents
     ```

2. **Error: API key 404 / retired model errors**
   * *Cause:* Using retired `gemini-1.5-*` models in your `.env` or system.
   * *Fix:* Verify your `.env` contains `GEMINI_MODEL=gemini-2.5-flash` (or `gemini-2.5-flash-lite`).

3. **Stale Code / Changes not appearing on Windows**
   * *Cause:* The hot-reload file watcher conflicts with the asyncio event loop needed to run the stdio MCP server subprocess.
   * *Fix:* Force-kill any background process on ports `18081` and `8090`, then restart the server:
     ```powershell
     $conns = Get-NetTCPConnection -LocalPort 18081, 8090 -ErrorAction SilentlyContinue; if ($conns) { Get-Process -Id $conns.OwningProcess -ErrorAction SilentlyContinue | Stop-Process -Force }
     uv run adk web app --host 127.0.0.1 --port 18081 --reload_agents
     ```

---

## Push to GitHub

1. Create a new repo at https://github.com/new
   - Name: `elderly-care-assistant`
   - Visibility: Public or Private
   - Do NOT initialize with README (you already have one)

2. In your terminal, navigate into your project folder:
   ```bash
   cd elderly-care-assistant
   git init
   git add .
   git commit -m "Initial commit: elderly-care-assistant ADK agent"
   git branch -M main
   git remote add origin https://github.com/rahulsinghdnb12-cloud/elderly-care-assistant.git
   git push -u origin main
   ```

3. Verify `.gitignore` includes:
   * `.env` (your API key — must NEVER be pushed)
   * `.venv/`
   * `__pycache__/`
   * `*.pyc`
   * `.adk/`

⚠️ **NEVER push `.env` to GitHub. Your API key will be exposed publicly.**

---

## Assets

### Project Cover Banner
![Project Cover Banner](file:///c:/Users/hp/OneDrive/Desktop/adk-worksspace/elderly-care-assistant/assets/cover_page_banner.png)

### Agent Workflow Diagram
![Agent Workflow Diagram](file:///c:/Users/hp/OneDrive/Desktop/adk-worksspace/elderly-care-assistant/assets/architecture_diagram.png)

---

## Demo Script

The spoken narration script for presenting this project can be found in [DEMO_SCRIPT.txt](file:///c:/Users/hp/OneDrive/Desktop/adk-worksspace/elderly-care-assistant/DEMO_SCRIPT.txt). It provides a timed 3-4 minute presentation guide with screen cues.
