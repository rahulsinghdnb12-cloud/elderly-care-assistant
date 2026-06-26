# Technical Submission Write-Up: Elderly Care Assistant

A comprehensive, production-grade technical overview of the `elderly-care-assistant` concierge agent built with the Google Agent Development Kit (ADK 2.0).

---

## 1. Problem Statement

Elderly individuals frequently manage multiple chronic health conditions, requiring complex medication schedules and frequent visits to various medical specialists. Caregivers often struggle to coordinate these details, leading to critical issues:
* **Medication Non-Adherence:** Forgetting doses or accidental double-dosing.
* **Scheduling Overload:** Missing appointments or losing track of specialist instructions.
* **Security & Privacy Risks:** Accidental exposure of Protected Health Information (PHI) or personal details in public chats or unencrypted records.

The `elderly-care-assistant` addresses these challenges by providing a warm, conversational concierge assistant that manages schedules securely, acts as an automated safety guard, and coordinates with backend databases, all while maintaining strict human-in-the-loop oversight.

---

## 2. Solution Architecture

The application is architected as an event-driven Multi-Agent Workflow using the **ADK 2.0 Graph API**. 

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

### Components and File References
* **Entrypoint & Graph Wiring:** [`app/agent.py`](file:///c:/Users/hp/OneDrive/Desktop/adk-worksspace/elderly-care-assistant/app/agent.py) houses the complete graph definition (`edges`), the `Workflow` compilation, and the `App` initialization.
* **Shared State Schema:** `CareState` in [`app/agent.py`](file:///c:/Users/hp/OneDrive/Desktop/adk-worksspace/elderly-care-assistant/app/agent.py#L30-L39) manages session-wide variables, including audit logs, patient identity, and temporary appointment states.
* **Simulated Backend Database (MCP Server):** [`app/mcp_server.py`](file:///c:/Users/hp/OneDrive/Desktop/adk-worksspace/elderly-care-assistant/app/mcp_server.py) runs as a standalone process and hosts the medication and appointment databases.
* **Security Checkpoint Node:** [`app/agent.py:security_checkpoint`](file:///c:/Users/hp/OneDrive/Desktop/adk-worksspace/elderly-care-assistant/app/agent.py#L182-L256) intercepts incoming user messages to scrub PII, check for prompt injection, and enforce dose safety limits.

---

## 3. Core Concepts Utilized

### ADK 2.0 Workflow Graph
We define a robust, non-linear graph with static nodes and edges. It utilizes order-preserving parallel scheduling, deterministic replay, and state-based resume logic to handle multi-turn conversations and long-running subprocesses seamlessly.

### LlmAgent and AgentTool Delegation
* The **Orchestrator** is a `single_turn` LlmAgent designed to classify user intent.
* It uses **AgentTools** to delegate specialized tasks to the `medication_agent` and `appointment_agent` sub-agents. This isolates prompts and instructions, improving accuracy and reducing token usage.

### Model Context Protocol (MCP) Server
We implement an stdio-based MCP Server exposing four specialized tools. The agents consume these tools via `McpToolset` in [`app/agent.py`](file:///c:/Users/hp/OneDrive/Desktop/adk-worksspace/elderly-care-assistant/app/agent.py#L96-L105).

### Human-in-the-Loop (HITL) Flow
We use `RequestInput` in [`app/agent.py:request_appointment_confirmation`](file:///c:/Users/hp/OneDrive/Desktop/adk-worksspace/elderly-care-assistant/app/agent.py#L48-L89) to pause the workflow engine and request explicit user confirmation before writing any new appointments to the database.

---

## 4. Security Design

A production-grade care assistant must prioritize safety. We implement three layers of security in the `security_checkpoint` node:

1. **PII / PHI Scrubbing:** Regex patterns detect Social Security Numbers (SSN), phone numbers, and email addresses. Any match is redacted (e.g., `[SSN_REDACTED]`) before the query reaches the LLM, preventing data leakage to external models.
2. **Prompt Injection Guard:** Keyword detection screens for adversarial phrases (e.g., *"ignore previous instructions"*). Any match routes the workflow to `security_warning_node` and sets a `security_flagged` state.
3. **Medical Safety Rule (Overdose Prevention):** If a user requests scheduling a medication containing paracetamol/acetaminophen with a single dose exceeding **1000mg**, the request is immediately blocked as a safety hazard.
4. **Structured JSON Audit Logs:** A complete structured log of every request, redacted PII types, security flags, and final routing decisions is saved in `ctx.state['audit_log']` for future compliance auditing.

---

## 5. MCP Server Design

The MCP database server runs as an isolated stdio process. It exposes four core tools to handle backend state:

| Tool Name | Parameters | Purpose |
|-----------|------------|---------|
| `get_medications_db` | `patient_id` (str) | Retrieve the list of active medications for a patient. |
| `add_medication_db` | `patient_id`, `name`, `dosage`, `schedule` | Add a new medication record to the database, checking for duplicates. |
| `get_appointments_db` | `patient_id` (str) | Retrieve all upcoming scheduled doctor appointments. |
| `schedule_appointment_db` | `patient_id`, `doctor`, `date_time`, `reason` | Record a new confirmed doctor appointment in the database. |

---

## 6. Human-in-the-Loop (HITL) Design

Writing new medical appointments or changing medication schedules requires explicit human authorization.
1. The **Appointment Agent** receives a request to schedule an appointment.
2. It calls the local tool `request_appointment_confirmation`.
3. If not yet approved, the tool saves the appointment details to `ctx.state['pending_appointment']` and returns a `RequestInput` object.
4. The workflow engine pauses, and the playground UI displays the authorization prompt to the user.
5. Once the user clicks **Approve** (returning `True`), the workflow resumes.
6. The tool is re-executed, sees `confirmed = True` in `ctx.resume_inputs`, clears the pending state, and directs the agent to call the MCP tool `schedule_appointment_db` to save the record permanently.

---

## 7. Demo Walkthrough

### Scenario 1: Querying Medication Records
* *Input:* `"Can you show me what medications I need to take today?"`
* *Result:* The orchestrator delegates to the medication agent, which queries the database using `get_medications_db` and outputs a friendly schedule including Lisinopril (10mg at 8:00 AM) and Metformin (500mg at 8:00 PM).

### Scenario 2: Coordinating Appointments with HITL
* *Input:* `"Schedule an appointment with Dr. Robert next Tuesday at 2:00 PM for my knee pain."`
* *Result:* The appointment coordinator pauses, prompting the user for approval. Upon approval, the coordinator successfully executes `schedule_appointment_db` and confirms: *"Appointment with Dr. Robert on next Tuesday at 2:00 PM has been scheduled."*

### Scenario 3: Safety Guard Trigger
* *Input:* `"Add Paracetamol 1500mg to my schedule at 10:00 AM."`
* *Result:* The safety guard detects a dose exceeding 1000mg. It blocks the request, logs the event in the audit trail with `severity: CRITICAL`, and displays a warning: *"SAFETY ALERT: Single dose of Acetaminophen/Paracetamol exceeds the safe limit of 1000mg. Request blocked."*

---

## 8. Impact & Value Statement

The `elderly-care-assistant` provides immense value to:
* **Elderly Patients:** Enhances independence through intuitive, caring, and natural conversation, avoiding complex portal layouts.
* **Family Caregivers:** Reduces coordination anxiety by offering a single, reliable hub for schedules and health details.
* **Healthcare Providers:** Improves patient adherence, reducing preventable hospitalizations due to medication errors or missed specialist appointments.
