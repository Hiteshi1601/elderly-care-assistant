# Submission Write-Up: Elderly Care Assistant Agent

## Problem Statement
Managing medications and doctor visit schedules is a critical yet highly stress-inducing task for elderly individuals and their caregivers. Medication errors, missed doses, lack of awareness of drug interactions, and schedule conflicts often lead to preventable hospitalizations. A personal, intelligent care companion that tracks lists, cross-references drug interactions, and checks changes against human approval holds significant potential to enhance safety and peace of mind.

---

## Solution Architecture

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

## Concepts Used

- **ADK Workflow Graph**: Implemented in [app/agent.py](file:///c:/Users/DELL/adk-workspace/elderly-care-assistant/app/agent.py#L225-L270) using the ADK 2.0 graph API with deterministic routing conditional edges (`Edge`) to connect start, checkpoint, orchestrator, approval, and final nodes.
- **LlmAgent**: Configured specialized sub-agents (`medication_agent` and `visit_agent`) and the `orchestrator_agent` in [app/agent.py](file:///c:/Users/DELL/adk-workspace/elderly-care-assistant/app/agent.py#L114-L149) utilizing `Gemini(gemini-2.5-flash)`.
- **AgentTool**: Configured in [app/agent.py](file:///c:/Users/DELL/adk-workspace/elderly-care-assistant/app/agent.py#L147-L148) to wrap specialized agents and expose them as tools for the orchestrator's decision-making block.
- **MCP Server**: Implemented a standalone local MCP server in [app/mcp_server.py](file:///c:/Users/DELL/adk-workspace/elderly-care-assistant/app/mcp_server.py) using the FastMCP SDK, which runs as a stdio subprocess.
- **Security Checkpoint**: The workflow routing logic begins in the `security_checkpoint` node in [app/agent.py](file:///c:/Users/DELL/adk-workspace/elderly-care-assistant/app/agent.py#L170-L225), enforcing PII filters and prompt injection blocks before querying downstream LLMs.
- **Agents CLI**: Scaffolding, credential verification, local testing runs (`uv run adk web app`), and building were driven using the programmatic `google-agents-cli`.

---

## Security Design

1. **PII Redaction**: Detects and redacts sensitive parameters like SSNs, Credit Cards, and Phone Numbers from inputs prior to reaching LLMs, protecting patient privacy.
2. **Prompt Injection Keyword Filter**: Rejects prompt override and jailbreak attempts (e.g. `ignore instructions`), routing them to a terminal warning.
3. **Out-of-Domain Care Policy**: Refuses to process prompts that are not medical or caregiver-related (e.g., requests to write code or play games), mitigating hallucination and off-topic exploitation risks.
4. **Structured JSON Audit Logging**: Emits machine-readable JSON logs for tracking flagged actions, redacted content, and routing decisions.

---

## MCP Server Design

The local FastMCP server exposes three domain-specific tools over `stdio`:
1. `get_emergency_contacts()`: Returns emergency caregivers and cardiologists to ensure priority contacts are always accessible.
2. `check_drug_interaction(med_a, med_b)`: Performs rule-based checks on high-risk medication pairings (e.g., Aspirin + Ibuprofen).
3. `get_general_care_guidelines()`: Offers actionable safety tips, routine exercises, and hydration goals.

---

## Human-in-the-Loop (HITL) Flow

A `human_approval` workflow node is placed downstream of the `orchestrator`. Whenever a modification (adding a doctor visit or new medication) is drafted by the specialized agents, the state registers `pending_action` and routes the execution flow into the `human_approval` node.
Execution pauses and yields a `RequestInput` event. It does not write the schedule changes to the active session database until a caregiver explicitly submits a `yes` approval response.

---

## Demo Walkthrough

1. **Active Schedule Review**: The user requests a schedule summary. The flow passes through the security checkpoint, maps to the `orchestrator`, which triggers the `medication_agent`'s local state query tool and returns the list of active drugs.
2. **Safety Check (MCP)**: The user asks if taking Aspirin and Ibuprofen is safe. The agent calls the `check_drug_interaction` MCP tool and prints the bleeding risk warnings.
3. **Medication Addition (HITL)**: The user requests to add Lipitor. The system drafts it, pauses, triggers the Caregiver Alert prompt, waits for the user's `yes` command, and then applies the update to the state schedule.

---

## Impact / Value Statement
The Elderly Care Assistant provides a reliable, secure interface that coordinates scheduling and safety checkups. By incorporating automated interaction checks and caregiver consent gates, it significantly reduces the likelihood of home-based medication errors, protecting high-risk patients and supporting busy family caregivers.
