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

import logging
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP Server
mcp = FastMCP("Elderly Care Database Server")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("elderly_care_mcp_server")

# In-memory simulated databases
MEDICATIONS_DB = {
    "P123": [
        {"name": "Lisinopril", "dosage": "10mg", "schedule": "8:00 AM"},
        {"name": "Metformin", "dosage": "500mg", "schedule": "8:00 PM"}
    ]
}

APPOINTMENTS_DB = {
    "P123": [
        {"doctor": "Dr. Davis (Cardiologist)", "date_time": "Next Monday at 10:00 AM", "reason": "Routine heart health checkup"}
    ]
}

# ============================================================================
# MEDICATION TOOLS
# ============================================================================

@mcp.tool()
def get_medications_db(patient_id: str) -> str:
    """Retrieve the patient's current medication schedule from the database.
    
    Args:
        patient_id: The unique ID of the patient (e.g. 'P123').
    """
    logger.info(f"Fetching medications for patient {patient_id}")
    meds = MEDICATIONS_DB.get(patient_id, [])
    if not meds:
        return f"No medications scheduled for patient {patient_id}."
    
    result = f"Database Medications for Patient {patient_id}:\n"
    for m in meds:
        result += f"- {m['name']} ({m['dosage']}) at {m['schedule']}\n"
    return result


@mcp.tool()
def add_medication_db(patient_id: str, name: str, dosage: str, schedule: str) -> str:
    """Add/Schedule a new medication for the patient in the database.
    
    Args:
        patient_id: The unique ID of the patient (e.g. 'P123').
        name: Name of the medication (e.g. Aspirin).
        dosage: Dosage amount (e.g. 81mg).
        schedule: Time of day (e.g. 9:00 AM).
    """
    logger.info(f"Adding medication {name} for patient {patient_id}")
    meds = MEDICATIONS_DB.setdefault(patient_id, [])
    
    # Check for duplicates
    for m in meds:
        if m["name"].lower() == name.lower() and m["schedule"].lower() == schedule.lower():
            return f"{name} is already scheduled at {schedule} in the database."
            
    new_med = {"name": name, "dosage": dosage, "schedule": schedule}
    meds.append(new_med)
    return f"Successfully added to database: {name} ({dosage}) at {schedule} for patient {patient_id}."

# ============================================================================
# APPOINTMENT TOOLS
# ============================================================================

@mcp.tool()
def get_appointments_db(patient_id: str) -> str:
    """Retrieve all scheduled doctor visits and appointments for the patient from the database.
    
    Args:
        patient_id: The unique ID of the patient (e.g. 'P123').
    """
    logger.info(f"Fetching appointments for patient {patient_id}")
    appts = APPOINTMENTS_DB.get(patient_id, [])
    if not appts:
        return f"No upcoming appointments found for patient {patient_id}."
        
    result = f"Database Doctor Appointments for Patient {patient_id}:\n"
    for a in appts:
        result += f"- {a['doctor']} on {a['date_time']} (Reason: {a['reason']})\n"
    return result


@mcp.tool()
def schedule_appointment_db(patient_id: str, doctor: str, date_time: str, reason: str) -> str:
    """Record a scheduled doctor visit or appointment in the database.
    
    Args:
        patient_id: The unique ID of the patient (e.g. 'P123').
        doctor: Name of the doctor/clinic (e.g. Dr. Smith).
        date_time: Date and time (e.g. 2026-07-10 at 2:00 PM).
        reason: Reason for the visit (e.g. Blood pressure follow-up).
    """
    logger.info(f"Scheduling appointment with {doctor} for patient {patient_id}")
    appts = APPOINTMENTS_DB.setdefault(patient_id, [])
    
    new_appt = {
        "doctor": doctor,
        "date_time": date_time,
        "reason": reason
    }
    appts.append(new_appt)
    return f"Successfully scheduled in database: Appointment with {doctor} on {date_time} for patient {patient_id}."

if __name__ == "__main__":
    # Start the FastMCP server using stdio transport
    mcp.run()
