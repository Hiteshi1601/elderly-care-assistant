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

import sys
from fastmcp import FastMCP

# Initialize the server
mcp = FastMCP("Elderly Care Helper MCP Server")

@mcp.tool()
def get_emergency_contacts() -> str:
    """Retrieves emergency contact information for the elderly patient's caregivers and doctors.

    Returns:
        A list of emergency contacts, relationships, and phone numbers.
    """
    contacts = [
        "1. Sarah Jenkins (Daughter/Primary Caregiver) - Phone: 555-0192",
        "2. Dr. Robert Davis (Cardiologist) - Phone: 555-0144",
        "3. Local Emergency Medical Services - Phone: 911",
    ]
    return "Emergency Contacts:\n" + "\n".join(contacts)

@mcp.tool()
def check_drug_interaction(med_a: str, med_b: str) -> str:
    """Checks for potential interactions between two medications.

    Args:
        med_a: First medication name.
        med_b: Second medication name.

    Returns:
        A warning if a potential interaction is found, or a safe message otherwise.
    """
    a_lower = med_a.lower().strip()
    b_lower = med_b.lower().strip()

    # Define some mock interaction warnings
    interactions = {
        ("aspirin", "ibuprofen"): "Moderate Warning: Both are NSAIDs. Concomitant use may increase the risk of gastrointestinal bleeding.",
        ("warfarin", "aspirin"): "High Warning: Severe bleeding risk. Do not combine without strict physician supervision.",
        ("metformin", "contrast dye"): "Moderate Warning: Temporary suspension of metformin may be required before and after medical imaging using iodinated contrast dye.",
    }

    # Check both combinations
    warning = interactions.get((a_lower, b_lower)) or interactions.get((b_lower, a_lower))
    if warning:
        return f"Interaction Found:\n{warning}"
    
    return f"No known major drug interactions found between {med_a} and {med_b}. Always consult a pharmacist for verification."

@mcp.tool()
def get_general_care_guidelines() -> str:
    """Retrieves general daily care guidelines, safety tips, and routine exercises for elderly patients.

    Returns:
        Daily care guidelines and checklist.
    """
    guidelines = [
        "- Hydration: Ensure the patient drinks at least 1.5 - 2 liters of water daily.",
        "- Mobility: Encourage 20-30 minutes of light walking or leg stretches to prevent stiffness.",
        "- Cognitive Activity: Include daily reading, puzzles, or memory recall exercises.",
        "- Fall Prevention: Keep pathways clear, use non-slip mats in the bathroom, and ensure adequate lighting.",
        "- Nutrition: Prioritize high-fiber meals, low sodium, and vitamins D & B12.",
    ]
    return "Daily Elderly Care Guidelines:\n" + "\n".join(guidelines)

if __name__ == "__main__":
    mcp.run()
