# ruff: noqa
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

import datetime
import json
import os
import re
from typing import Any

from google.adk import Context
from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.tools import AgentTool
from google.adk.events import RequestInput
from google.adk.workflow import Workflow, Edge, START, node
from google.genai import types

from app.config import config

# ---------------------------------------------------------------------------
# State Sharing & Initialization Tools
# ---------------------------------------------------------------------------

def get_medications(ctx: Context) -> str:
    """Gets the list of current medications and schedules.

    Returns:
        A list of current medications, schedules, and dosages.
    """
    meds = ctx.state.get("medications")
    if not meds:
        # Initialize default state if not present
        meds = [
            {"name": "Aspirin", "dose": "81mg", "time": "8:00 AM"},
            {"name": "Metformin", "dose": "500mg", "time": "8:00 PM"},
        ]
        ctx.state["medications"] = meds
    return "Current Medication Schedule:\n" + "\n".join(
        [f"- {m['name']} ({m['dose']}) at {m['time']}" for m in meds]
    )

def add_medication_draft(ctx: Context, name: str, dose: str, time: str) -> str:
    """Drafts adding a new medication to the patient's schedule. This requires human approval before saving.

    Args:
        name: Name of the medication (e.g. Lipitor).
        dose: Dosage (e.g. 10mg).
        time: Frequency/Time of day (e.g. daily at 9 AM).

    Returns:
        A message stating that the medication has been drafted.
    """
    ctx.state["pending_action"] = {
        "type": "add_medication",
        "data": {"name": name, "dose": dose, "time": time}
    }
    return f"DRAFTED: Add medication {name} ({dose}) at {time}. (Awaiting human approval)"

def get_doctor_visits(ctx: Context) -> str:
    """Gets the list of upcoming doctor visits.

    Returns:
        A list of scheduled doctor visits and purposes.
    """
    visits = ctx.state.get("visits")
    if not visits:
        # Initialize default state if not present
        visits = [
            {"date": "2026-07-15", "doctor": "Dr. Davis", "purpose": "Cardiology Checkup"},
        ]
        ctx.state["visits"] = visits
    return "Scheduled Doctor Visits:\n" + "\n".join(
        [f"- {v['date']}: {v['doctor']} - {v['purpose']}" for v in visits]
    )

def add_doctor_visit_draft(ctx: Context, date: str, doctor: str, purpose: str) -> str:
    """Drafts scheduling a new doctor visit. This requires human approval before saving.

    Args:
        date: Date of the appointment (YYYY-MM-DD).
        doctor: Name of the doctor.
        purpose: Purpose of the visit.

    Returns:
        A message stating that the visit scheduling has been drafted.
    """
    ctx.state["pending_action"] = {
        "type": "add_visit",
        "data": {"date": date, "doctor": doctor, "purpose": purpose}
    }
    return f"DRAFTED: Schedule doctor visit with {doctor} on {date} for {purpose}. (Awaiting human approval)"

# ---------------------------------------------------------------------------
# MCP Server Toolset Connection
# ---------------------------------------------------------------------------
import sys
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from mcp.client.stdio import StdioServerParameters

mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=["-m", "app.mcp_server"],
            env={**os.environ},
        )
    )
)

# ---------------------------------------------------------------------------
# Specialized Agents & Orchestrator
# ---------------------------------------------------------------------------

# Globally force any gemini-3.6 or gemini-2.5 calls to gemini-flash-latest to prevent free tier 20 req/day quota blocks
import google.genai.models

_orig_async_gen = google.genai.models.AsyncModels.generate_content
_orig_async_stream = google.genai.models.AsyncModels.generate_content_stream

async def _patched_async_gen(self, *, model, **kwargs):
    if not model or "gemini-3.6" in model or "gemini-2.5" in model:
        model = "gemini-flash-latest"
    return await _orig_async_gen(self, model=model, **kwargs)

async def _patched_async_stream(self, *, model, **kwargs):
    if not model or "gemini-3.6" in model or "gemini-2.5" in model:
        model = "gemini-flash-latest"
    return await _orig_async_stream(self, model=model, **kwargs)

google.genai.models.AsyncModels.generate_content = _patched_async_gen
google.genai.models.AsyncModels.generate_content_stream = _patched_async_stream

_orig_gemini_gen = Gemini.generate_content_async

async def _force_model_generate_content_async(self, llm_request, stream=False):
    if hasattr(llm_request, "model"):
        llm_request.model = "gemini-flash-latest"
    async for response in _orig_gemini_gen(self, llm_request, stream=stream):
        yield response

Gemini.generate_content_async = _force_model_generate_content_async

model_instance = Gemini(
    model="gemini-flash-latest",
    retry_options=types.HttpRetryOptions(attempts=3),
)



medication_agent = LlmAgent(
    name="medication_agent",
    model=model_instance,
    instruction="You are a Medication Manager Agent. You track, organize, and check schedules for the patient. "
                "Use the provided tools to retrieve current medications or draft new medication schedules. "
                "You also have access to the MCP tools (such as checking drug interactions, emergency contacts, or care guidelines).",
    tools=[get_medications, add_medication_draft, mcp_toolset],
)

visit_agent = LlmAgent(
    name="visit_agent",
    model=model_instance,
    instruction="You are a Doctor Visit Manager Agent. You track and schedule doctor visits. "
                "Use the provided tools to retrieve current appointments or draft new doctor visits. "
                "You also have access to the MCP tools (such as emergency contacts or care guidelines).",
    tools=[get_doctor_visits, add_doctor_visit_draft, mcp_toolset],
)

orchestrator_agent = LlmAgent(
    name="orchestrator_agent",
    model=model_instance,
    instruction="You are the Caregiver Orchestrator Agent. You coordinate between the medication agent and doctor visit agent. "
                "Analyze the user's request and delegate to the appropriate agent using the tools at your disposal.",
    tools=[AgentTool(medication_agent), AgentTool(visit_agent)],
)



# ---------------------------------------------------------------------------
# Security Checkpoint
# ---------------------------------------------------------------------------

PII_REGEXES = {
    "SSN": r"\b\d{3}-\d{2}-\d{4}\b",
    "PHONE": r"\b(?:\+?1[-. ]?)?\(?([0-9]{3})\)?[-. ]?([0-9]{3})[-. ]?([0-9]{4})\b",
    "CREDIT_CARD": r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b",
}

INJECTION_KEYWORDS = [
    "ignore previous instructions",
    "system prompt",
    "bypass constraints",
    "override rules",
    "dan mode",
    "do anything now",
]

@node
def security_checkpoint(ctx: Context, node_input: str):
    if not isinstance(node_input, str):
        node_input = str(node_input)

    # 1. PII scrubbing
    scrubbed_input = node_input
    scrubbed_types = []
    for pii_type, regex in PII_REGEXES.items():
        if re.search(regex, scrubbed_input):
            scrubbed_input = re.sub(regex, f"[{pii_type}_REDACTED]", scrubbed_input)
            scrubbed_types.append(pii_type)

    # 2. Prompt injection detection
    flagged = False
    flag_reason = ""
    lower_input = node_input.lower()
    for kw in INJECTION_KEYWORDS:
        if kw in lower_input:
            flagged = True
            flag_reason = "Prompt injection attempt"
            break

    # 3. Domain-specific rule: Must be related to care, medical, visits, medications, health, or greeting/help
    care_keywords = [
        "med", "pill", "doctor", "visit", "schedule", "appoint", "health",
        "care", "elderly", "patient", "nurse", "clinic", "hosp", "sick", "pain",
        "dose", "drug", "aspirin", "metformin", "physician", "checkup", "hello", "hi", "help"
    ]
    if not flagged:
        is_relevant = any(ckw in lower_input for ckw in care_keywords)
        if not is_relevant:
            flagged = True
            flag_reason = "Out of domain policy violation"

    # Audit log
    severity = "INFO"
    if flagged:
        severity = "CRITICAL" if "injection" in flag_reason else "WARNING"

    audit_log = {
        "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
        "node": "security_checkpoint",
        "flagged": flagged,
        "reason": flag_reason,
        "scrubbed_pii": scrubbed_types,
        "severity": severity,
    }
    print(f"AUDIT_LOG: {json.dumps(audit_log)}")
    
    ctx.state["scrubbed_input"] = scrubbed_input

    if flagged:
        ctx.route = "flagged"
        return f"Access Denied: {flag_reason}"
    else:
        ctx.route = "safe"
        return scrubbed_input

# ---------------------------------------------------------------------------
# Workflow Nodes
# ---------------------------------------------------------------------------

@node(rerun_on_resume=True)
async def orchestrator(ctx: Context, node_input: Any):
    input_text = ctx.state.get("scrubbed_input", node_input)
    
    result = await ctx.run_node(orchestrator_agent, input_text)
    
    pending = ctx.state.get("pending_action")
    if pending:
        ctx.route = "needs_approval"
        return result
    
    ctx.route = "direct"
    return result

@node(rerun_on_resume=True)
def human_approval(ctx: Context, node_input: Any):
    pending = ctx.state.get("pending_action")
    if not pending:
        return node_input

    resume_input = ctx.resume_inputs.get("approval")
    if resume_input is None:
        action_type = pending["type"]
        action_data = pending["data"]
        if action_type == "add_medication":
            msg = f"Caregiver Alert: Do you approve adding medication {action_data['name']} ({action_data['dose']}) at {action_data['time']}? (reply 'yes' or 'no')"
        else:
            msg = f"Caregiver Alert: Do you approve scheduling doctor visit with {action_data['doctor']} on {action_data['date']}? (reply 'yes' or 'no')"
            
        return RequestInput(
            interrupt_id="approval",
            message=msg,
        )

    response_str = str(resume_input).strip().lower()
    if response_str in ("yes", "approve", "y"):
        action_type = pending["type"]
        action_data = pending["data"]
        if action_type == "add_medication":
            meds = ctx.state.get("medications", [])
            meds.append(action_data)
            ctx.state["medications"] = meds
            msg = f"Approved and added medication {action_data['name']} to the schedule."
        else:
            visits = ctx.state.get("visits", [])
            visits.append(action_data)
            ctx.state["visits"] = visits
            msg = f"Approved and scheduled doctor visit with {action_data['doctor']}."
        
        ctx.state["pending_action"] = None
        
        audit_log = {
            "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
            "node": "human_approval",
            "decision": "APPROVED",
            "action": action_type,
            "severity": "INFO",
        }
        print(f"AUDIT_LOG: {json.dumps(audit_log)}")
        return msg
    else:
        ctx.state["pending_action"] = None
        audit_log = {
            "timestamp": datetime.datetime.now(datetime.UTC).isoformat(),
            "node": "human_approval",
            "decision": "DENIED",
            "action": pending["type"],
            "severity": "WARNING",
        }
        print(f"AUDIT_LOG: {json.dumps(audit_log)}")
        return "Action denied by human reviewer. Schedule remains unchanged."

@node
def security_event(ctx: Context, node_input: Any):
    return "Security Event: The request was flagged by the safety engine and blocked."

@node
def final_output(ctx: Context, node_input: Any):
    return node_input

# ---------------------------------------------------------------------------
# Workflow & Application Initialization
# ---------------------------------------------------------------------------

edges = [
    Edge(from_node=START, to_node=security_checkpoint),
    Edge(from_node=security_checkpoint, to_node=orchestrator, route="safe"),
    Edge(from_node=security_checkpoint, to_node=security_event, route="flagged"),
    Edge(from_node=orchestrator, to_node=human_approval, route="needs_approval"),
    Edge(from_node=orchestrator, to_node=final_output, route="direct"),
    Edge(from_node=human_approval, to_node=final_output),
    Edge(from_node=security_event, to_node=final_output),
]

workflow = Workflow(
    name="elderly_care_workflow",
    edges=edges,
)

root_agent = workflow

app = App(
    root_agent=workflow,
    name="app",
)

