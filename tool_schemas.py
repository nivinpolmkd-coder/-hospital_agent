TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "find_doctors",
            "description": "Search doctors by specialization. Returns ID, name, specialty, experience.",
            "parameters": {
                "type": "object",
                "properties": {"specialization": {"type": "string"}},
                "required": ["specialization"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "check_availability",
            "description": "Available dates for doctor+slot. Slots:1=9AM...6=4PM. Returns next 3 dates.",
            "parameters": {
                "type": "object",
                "properties": {
                    "doctor_id": {"type": "integer"},
                    "slot_id": {"type": "integer"}
                },
                "required": ["doctor_id", "slot_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "book_appointment",
            "description": "Book appointment. Returns ID. Date stored in symptoms field.",
            "parameters": {
                "type": "object",
                "properties": {
                    "patient_name": {"type": "string"},
                    "doctor_id": {"type": "integer"},
                    "slot_id": {"type": "integer"},
                    "symptoms": {"type": "string"}
                },
                "required": ["patient_name", "doctor_id", "slot_id", "symptoms"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_confirmation",
            "description": "Get full appointment details by ID.",
            "parameters": {
                "type": "object",
                "properties": {"appointment_id": {"type": "integer"}},
                "required": ["appointment_id"]
            }
        }
    }
]