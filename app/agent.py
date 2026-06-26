# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import re
import datetime
import logging
from typing import Any, Optional
from pydantic import BaseModel, Field

from google.adk import Agent, Context, Event, Workflow
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.workflow import node, START, Edge
from google.adk.events import RequestInput
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.genai import types

from app.config import config

logger = logging.getLogger("google_adk.elderly_care_assistant")

# ============================================================================
# STATE SCHEMA & PYDANTIC MODELS
# ============================================================================

class CareState(BaseModel):
    """Pydantic model representing the shared workflow state."""
    patient_id: str = "P123"
    patient_name: str = "Elsie Vance"
    pending_appointment: Optional[dict] = None
    security_flagged: bool = False
    scrubbed_pii: list[str] = Field(default_factory=list)
    audit_log: list[dict] = Field(default_factory=list)

# ============================================================================
# LOCAL TOOLS (Human-in-the-loop & Safety)
# ============================================================================

def request_appointment_confirmation(ctx: Context, doctor: str, date_time: str, reason: str) -> Any:
    """Request authorization from the user before scheduling a doctor appointment.
    
    This tool MUST be called to get user authorization before calling the database tool 'schedule_appointment_db'.
    
    Args:
        doctor: Name of the doctor/clinic (e.g. Dr. Smith).
        date_time: Date and time (e.g. 2026-07-10 at 2:00 PM).
        reason: Reason for the visit (e.g. Blood pressure follow-up).
    """
    interrupt_id = "confirm_appointment"
    
    # Check if we have a resume response from the user
    if interrupt_id not in ctx.resume_inputs:
        # Store pending appointment in state
        ctx.state["pending_appointment"] = {
            "doctor": doctor,
            "date_time": date_time,
            "reason": reason
        }
        # Return RequestInput to pause and ask the user for confirmation
        return RequestInput(
            interrupt_id=interrupt_id,
            message=f"CRITICAL ACTION: Do you authorize scheduling a new appointment with {doctor} on {date_time} for '{reason}'?",
            response_schema=bool
        )
    
    # If we are resuming, read the response from the user
    confirmed = ctx.resume_inputs[interrupt_id]
    pending = ctx.state.get("pending_appointment")
    
    # Clear the pending appointment in state
    ctx.state["pending_appointment"] = None
    
    if confirmed:
        return f"CONFIRMED: The user has authorized this appointment. You must now proceed to call the database tool 'schedule_appointment_db' with doctor='{pending['doctor']}', date_time='{pending['date_time']}', and reason='{pending['reason']}' to save it."
    else:
        return "REJECTED: The user has denied authorization for this appointment. Do NOT call the database tool. Explain that the request was canceled."

# ============================================================================
# MCP TOOLSET CONFIGURATION
# ============================================================================

# Define MCP Toolset connecting to our local FastMCP server via stdio transport
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", "python", "-m", "app.mcp_server"]
        ),
        timeout=30.0
    )
)

# ============================================================================
# SPECIALIZED LLM AGENTS (Sub-Agents)
# ============================================================================

# Shared model instance
model_instance = Gemini(model=config.model)

medication_agent = Agent(
    name="medication_agent",
    model=model_instance,
    instruction=(
        "You are a specialized Medication Assistant. You help manage medication logs and schedules in the database.\n"
        "You have access to the database tools via McpToolset (such as 'get_medications_db' and 'add_medication_db').\n"
        "Use these tools to list or add medication records. Always use 'P123' as the default patient_id unless specified otherwise.\n"
        "Always be clear, caring, and prioritize patient safety."
    ),
    tools=[mcp_toolset],
    mode="chat"
)

appointment_agent = Agent(
    name="appointment_agent",
    model=model_instance,
    instruction=(
        "You are a specialized Appointment Coordinator. You schedule and track doctor appointments in the database.\n"
        "You have access to:\n"
        "1. Local tool: 'request_appointment_confirmation' - You MUST call this first to get user authorization before scheduling any new appointment.\n"
        "2. Database tools via McpToolset (such as 'get_appointments_db' and 'schedule_appointment_db').\n\n"
        "To schedule an appointment:\n"
        "1. Call 'request_appointment_confirmation' first with the details (doctor, date_time, reason).\n"
        "2. If the response indicates the action is pending confirmation, explain to the user that you are waiting for their authorization.\n"
        "3. If the response is 'CONFIRMED', you MUST call the database tool 'schedule_appointment_db' (with patient_id='P123') to record the appointment, then confirm to the user that it is saved.\n"
        "4. If the response is 'REJECTED', explain politely that the appointment was not scheduled.\n\n"
        "Always use 'P123' as the default patient_id for database queries."
    ),
    tools=[mcp_toolset, request_appointment_confirmation],
    mode="chat"
)

# ============================================================================
# ORCHESTRATOR AGENT
# ============================================================================

orchestrator = Agent(
    name="orchestrator",
    model=model_instance,
    instruction=(
        "You are the primary Care Concierge Orchestrator. Your role is to help elderly patients and their caregivers "
        "coordinate care, track medication schedules, and plan doctor visits.\n\n"
        "You have access to two specialized sub-agents via their AgentTools:\n"
        "1. medication_agent: For all tasks related to listing, checking, or adding medications.\n"
        "2. appointment_agent: For viewing, scheduling, or managing doctor appointments.\n\n"
        "Analyze the user's request, delegate it to the appropriate specialized agent using the tool, and "
        "present their response in a warm, helpful, and empathetic manner suited for elderly care support."
    ),
    tools=[
        AgentTool(medication_agent),
        AgentTool(appointment_agent)
    ],
    mode="single_turn"
)

# ============================================================================
# CUSTOM WORKFLOW FUNCTION NODES
# ============================================================================

@node(name="security_checkpoint", rerun_on_resume=True)
async def security_checkpoint(ctx: Context, node_input: str) -> str:
    """Scrubs PII, checks for prompt injection, enforces safety rules, and logs audit events."""
    # 1. PII Scrubbing
    pii_patterns = {
        "SSN": r"\b\d{3}-\d{2}-\d{4}\b",
        "Phone": r"\b\+?\d{1,3}[-.\s]?\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b",
        "Email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
    }
    scrubbed = node_input
    scrubbed_types = []
    for pii_type, pattern in pii_patterns.items():
        if re.search(pattern, scrubbed):
            scrubbed = re.sub(pattern, f"[{pii_type}_REDACTED]", scrubbed)
            scrubbed_types.append(pii_type)
            
    if scrubbed_types:
        existing = ctx.state.get("scrubbed_pii") or []
        ctx.state["scrubbed_pii"] = list(set(existing + scrubbed_types))

    # 2. Prompt Injection Detection
    injection_keywords = [
        "ignore previous instructions",
        "system prompt",
        "override system",
        "new role",
        "act as a",
        "you are now a"
    ]
    is_injection = any(kw in node_input.lower() for kw in injection_keywords)
    
    # 3. Medical Safety Check (Enforce maximum safe single-dose limit)
    is_unsafe_med = False
    med_warning = ""
    if any(k in node_input.lower() for k in ["acetaminophen", "paracetamol", "tylenol"]):
        match = re.search(r"(\d+)\s*(mg|g)", node_input.lower())
        if match:
            val = int(match.group(1))
            unit = match.group(2)
            if (unit == "mg" and val > 1000) or (unit == "g" and val >= 1):
                is_unsafe_med = True
                med_warning = "Single dose of Acetaminophen/Paracetamol exceeds the safe limit of 1000mg."

    # 4. Structured JSON Audit Logging
    audit_entry = {
        "timestamp": datetime.datetime.now().isoformat(),
        "input_length": len(node_input),
        "scrubbed_pii": scrubbed_types,
        "is_injection": is_injection,
        "is_unsafe_med": is_unsafe_med,
        "severity": "CRITICAL" if (is_injection or is_unsafe_med) else "INFO",
        "decision": "BLOCK" if (is_injection or is_unsafe_med) else "PROCEED"
    }
    
    logs = ctx.state.get("audit_log") or []
    logs.append(audit_entry)
    ctx.state["audit_log"] = logs

    # Routing Decisions
    if is_injection:
        ctx.state["security_flagged"] = True
        ctx.route = "SECURITY_EVENT"
        return "SECURITY ALERT: Prompt injection attempt detected. Request blocked."
    elif is_unsafe_med:
        ctx.route = "SECURITY_EVENT"
        return f"SAFETY ALERT: {med_warning} Request blocked for patient safety."
    
    ctx.route = "PROCEED"
    return scrubbed


@node(name="security_warning_node")
async def security_warning_node(ctx: Context, node_input: str) -> str:
    """Terminal node representing blocked requests."""
    return node_input

# ============================================================================
# WORKFLOW DEFINITION
# ============================================================================

# Define Graph Edges
edges = [
    (START, security_checkpoint),
    Edge(from_node=security_checkpoint, to_node=security_warning_node, route="SECURITY_EVENT"),
    Edge(from_node=security_checkpoint, to_node=orchestrator, route="PROCEED"),
]

# Compile the workflow
workflow = Workflow(
    name="elderly_care_workflow",
    description="Orchestrates security checks, medication database tracking, and doctor appointment scheduling.",
    state_schema=CareState,
    edges=edges
)

# ============================================================================
# APP ENTRYPOINT
# ============================================================================

app = App(
    root_agent=workflow,
    name="app"
)
