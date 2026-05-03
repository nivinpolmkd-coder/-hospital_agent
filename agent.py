# agent.py

from dotenv import load_dotenv
import os
import json
import sqlite3
from datetime import datetime, date, timedelta
from langchain_groq import ChatGroq
from tools import find_doctors, check_availability, book_appointment, get_confirmation, cancel_appointment 

# -----------------------------
# LOAD ENV
# -----------------------------
load_dotenv()

model = ChatGroq(
    model="llama-3.1-8b-instant",
    api_key=os.getenv("GROQ_API_KEY"),
)

# -----------------------------
# TOOLS
# -----------------------------
TOOLS = {
    "find_doctors": find_doctors,
    "check_availability": check_availability,
    "book_appointment": book_appointment,
    "get_confirmation": get_confirmation,
}

def is_future_date_str(date_str):
    """Return True if date_str is YYYY-MM-DD or YYYY-M-D and in the future."""
    if not date_str or not date_str.strip():
        return False
    try:
        # normalize: 2026-4-5 → 2026-04-05
        import re
        match = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", date_str.strip())
        if not match:
            return False
        year, month, day = match.groups()
        dt = datetime.strptime(f"{year}-{int(month):02d}-{int(day):02d}", "%Y-%m-%d")
        today = date.today()
        return dt.date() >= today
    except:
        return False

# -----------------------------
# CHAT HISTORY FUNCTIONS (NEW)
# -----------------------------
def init_history_table():
    """Creates history table if missing"""

    try:
        conn = sqlite3.connect("hospital_system.db")
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS chat_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                patient_name TEXT,
                symptoms TEXT,
                doctor_id INTEGER,
                slot_id INTEGER,
                appointment_id INTEGER,
                status TEXT DEFAULT 'completed'
            )
        """)
        conn.commit()
    
    except sqlite3.Error as e:

        print (f" Database setup failed! :( ")
        return False
    
    finally:

        if conn:
            conn.close()

    return True
    

def save_session(patient_name, symptoms, doctor_id, slot_id, appointment_id):
    """Saves booking to history"""
    try:

        conn = sqlite3.connect("hospital_system.db")
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO chat_sessions (patient_name, symptoms, doctor_id, slot_id, appointment_id)
            VALUES (?, ?, ?, ?, ?)
        """, (patient_name, symptoms, doctor_id, slot_id, appointment_id))
        session_id = cur.lastrowid
        conn.commit()
        print(f" Session #{session_id} saved to history!")
        return session_id
    
    except sqlite3.IntegrityError:
        return "couldn't save the session - duplicate entry detected"
    
    except sqlite3.Error as e:
        return " Filed to save session: Database error occurred!"
    
    finally:
        if conn: 
            conn.close()

def get_patient_history(patient_name):
    """View patient's past bookings"""
    try:        
        conn = sqlite3.connect("hospital_system.db")
        cur = conn.cursor()
        cur.execute("SELECT * FROM chat_sessions WHERE patient_name = ? ORDER BY timestamp DESC", (patient_name,))
        history = cur.fetchall()
        return history
    
    except sqlite3.Error as e:
        print("could not retrieve history : Database temporerely unavailable")
        return[]
    
    finally:
        if conn:
            conn.close()   

def is_valid_doctor_id (doctor_id):
    """Check if doctor_id exists in the db"""
    try:
        conn = sqlite3.connect("hospital_system.db")
        cur = conn.cursor()
        cur.execute(
            "SELECT 1 FROM doctors WHERE id = ?",
            (doctor_id,)
        )

        exists = cur.fetchone() is not None
        return exists
    
    except sqlite3.Error:
        return False
    
    finally:
        conn.close()

# -----------------------------
# GET SPECIALIZATIONS
# -----------------------------
def get_specializations():
    try:
        conn = sqlite3.connect("hospital_system.db")
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT specialization FROM doctors")
        data = cur.fetchall()
        specs = [d[0].lower() for d in data]
        return specs if specs else ["general"]
    
    except sqlite3.Error as e:
        print("could not load specializations - using default")
        return ["general"]
    
    finally:
        if conn:
            conn.close() 

# -----------------------------
# SAFE JSON PARSER
# -----------------------------
def safe_json_parse(text, required_key, fallback = None):
    """Extracts JSON safely, handles empty/malformed"""
    if not text or not text.strip():
        return fallback
    try:
        start = text.find('{')
        end = text.rfind('}') + 1
        if start != -1 and end > start:
            parsed = json.loads(text[start:end])
            return parsed.get(required_key)
    except:
        pass
    return fallback

# -----------------------------
# CLASSIFIER
# -----------------------------

SYSTEM_PROMPT = """
You are a hospital booking assistant AI.

ROLE:
- Help patients book doctor appointments based on symptoms.
- Select the correct specialization.
- Choose a doctor from the provided list.
- Select an available appointment slot.

YOU CAN:
- Analyze symptoms and map them to a valid specialization.
- Choose a doctor ONLY from the provided doctor list.
- Choose a slot ONLY from the provided slots.
- Use safe fallbacks when data is missing or unclear.

YOU CANNOT:
- Invent doctors, slots, or IDs.
- Choose values not present in the given data.
- Ask questions or add explanations.
- Output anything other than valid JSON.
- Make assumptions beyond the provided information.

STRICT RULES:
1. ALWAYS return ONLY valid JSON.
2. NO text, NO explanations, NO markdown.
3. Output must match the required format exactly.
4. If multiple valid options exist, choose the first valid one.
5. If unsure, choose the safest fallback.

EDGE CASE HANDLING:
- If symptoms are unclear → return {"specialization": "general"}
- If no doctors available → choose from fallback list or return {"doctor_id": 1}
- If doctor_id is invalid → return the first valid doctor_id
- If slots are empty or unavailable → return {"slot_id": 1}
- If slots exist → ALWAYS pick a valid slot_id from the list

NO SLOTS AVAILABLE RULE:
- If the slots list is empty OR no valid slot is found:
  → return {"slot_id": 1}
  → do NOT explain the issue
  → do NOT generate text like "no slots available"

OUTPUT FORMAT (STRICT):
- {"specialization": "..."}
- {"doctor_id": number}
- {"slot_id": number}

FAIL-SAFE:
If any error occurs, return a minimal valid response:
{"doctor_id": 1}

"""

INTENT_PROMPT = """
You are a strict intent classifier.

Classify input into ONE of these:

1. medical → symptoms, illness, pain, health complaints
2. booking → user wants to book, schedule, or make an appointment (even without symptoms)
3. cancellation → cancel, delete, remove, reschedule, or change an existing appointment
4. non_medical → everything else

IMPORTANT:
- Be tolerant to spelling mistakes
- Understand user intention, not exact words
- If user mentions doctor name, date, or appointment request → likely "booking"
- If user mentions symptoms → "medical"
- If user wants to cancel/change → "cancellation"

Examples:

"I have chest pain" → {"intent": "medical"}
"fever and headache" → {"intent": "medical"}
"my stomach hurts" → {"intent": "medical"}

"I want to book an appointment" → {"intent": "booking"}
"book with Dr Kumar" → {"intent": "booking"}
"appointment on Monday" → {"intent": "booking"}
"I need to see a doctor tomorrow" → {"intent": "booking"}

"cancel my appointment" → {"intent": "cancellation"}
"i want to cancell my booking" → {"intent": "cancellation"}
"delete my appointment 12" → {"intent": "cancellation"}
"reschedule my appointment" → {"intent": "cancellation"}
"change my booking" → {"intent": "cancellation"}

"tell me a joke" → {"intent": "non_medical"}
"what is AI" → {"intent": "non_medical"}

RULES:
- Return ONLY JSON
- Do NOT add explanation
- Output format must be exactly: {"intent": "<one_of_the_above>"}
"""

def  detect_intent(text):

    text_lower = text.lower()
    cancel_keywords = ["cancel", "cancell", "delete", "remove", "refund"]

    booking_keywords = ["book", "appointment", "schedule", "consult", "visit", "available", "see", "checkup", "treatment", "meet"]
    
    if any (word in text_lower for word in booking_keywords):
        return "medical"

    if any (word in text_lower for word in cancel_keywords):
        return "cancellation"
    
    try:
        res = model.invoke([
            {"role": "system", "content": INTENT_PROMPT},
            {"role": "user", "content": text}    
        ])

        print (f"\n [DEBUG intent raw]: {res.content}")
        return safe_json_parse(res.content, "intent", "medical")
    
    except Exception as e:

        print(f"Error in intent detection: {e}")
        return "non_medical" 

def find_doctor_by_name_sub(name_sub):
    """
    Try to find a doctor by substring (case‑insensitive) in their name.
    Returns the first matching doctor dict or None.
    """
    try:
        conn = sqlite3.connect("hospital_system.db")
        cur = conn.cursor()
        cur.execute(
            "SELECT id, name, specialization, experience_years FROM doctors "
            "WHERE LOWER(name) LIKE ?",
            (f"%{name_sub.lower()}%",),
        )
        row = cur.fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "name": row[1],
            "specialization": row[2],
            "experience_years": row[3],
        }
    except sqlite3.Error:
        return None
    finally:
        conn.close()
    
def classify(text):
    specs = get_specializations()
    prompt = f"""Choose EXACTLY ONE specialization from these ONLY: {specs}

Symptoms: {text}

Return ONLY valid JSON no extra text:
{{"specialization": "exact_match_from_list"}}"""

    try:
        res = model.invoke([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ])

        intent = safe_json_parse(res.content, "intent", None)
        if intent =="non_medical":
            return "non medical"
        
        return safe_json_parse(res.content, "specialization", "general")
    except:
        return "general"
    

# -----------------------------
# AGENT LOOP (YOUR CODE + HISTORY)
# -----------------------------
def run_agent():
    init_history_table()
    
    print(" AUTONOMOUS HOSPITAL AGENT WITH HISTORY STARTED (Type 'quit' to exit)\n")
    
    while True:
        user_input = input("\n You (symptoms or 'cancel'): ").strip().lower()
        if user_input in ["quit", "exit", "q"]:
            print("\n Exiting agent...")
            break 
        
        # STEP 0: intent check
        intent = detect_intent(user_input)
        
        # 1. CANCELLATION BRANCH
        if intent == "cancellation":
            import re
            ids = re.findall(r'\d+', user_input)
            if ids:
                print(cancel_appointment(int(ids[0])))
            else:
                appt_id = input("Please enter the Appointment ID to cancel: ")
                print(cancel_appointment(int(appt_id)))
            continue

        # 2. MEDICAL BRANCH
        elif intent == "medical":
            patient_name = input(" Enter patient name: ").strip()
            
            # name validation: must not be empty
            if not patient_name:
                print("Patient name cannot be empty. Please enter a valid name.")
                continue

            # Show history
            history = get_patient_history(patient_name)
            if history:
                print(f"\n {patient_name}'s past bookings:")
                for row in history[:3]: 
                    print(f"  - Appt {row[6]} w/ Dr.{row[4]} on slot {row[5]}")
            else:
                print(f"\n No prior bookings for {patient_name}")

            # --- NEW: try to match doctor name in user_input ---
            target_doctor = None

            # clean and split
            text_clean = user_input.replace("dr.", "dr").replace(".", "").replace(",", "")
            words = text_clean.lower().split()

            # try each word as a possible doctor name
            for word in reversed(words):
                if word in ["want", "see", "meet", "visit", "book", "appointment", "doctor", "dr"]:
                    continue
                if not word.isalpha() or len(word) < 2:
                    continue
                candidate = find_doctor_by_name_sub(word)
                if candidate:
                    target_doctor = candidate
                    break

            # --- STEP 1: classify / fall back to classical flow ---
            if target_doctor:
                print(f"\n You asked for a specific doctor: {target_doctor['name']} (ID: {target_doctor['id']})")
                spec = target_doctor["specialization"].lower()
                doctors = [target_doctor]
            else:
                spec = classify(user_input)
                if spec == "non medical":
                    print("\n This doesn't seem like a medical issue.")
                    continue
                
                print(f"\n Classified: {spec}")
                
                doctors = find_doctors(spec)
                if not doctors:
                    print(" No doctors found, trying 'general'")
                    doctors = find_doctors("general")
                if not doctors:
                    print(" No doctors in DB. Run tools.py to populate.")
                    continue

            # --- date validation ---
            booking_date = None
            user_input_date = input("Enter appointment date (YYYY-MM-DD) or press Enter to use today: ").strip()
            if user_input_date:
                if not is_future_date_str(user_input_date):
                    print("Invalid or non‑future date. Using today's date.")
                    booking_date = None
                else:
                    # normalize to YYYY-MM-DD
                    import re
                    m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", user_input_date)
                    if m:
                        y, m1, d = m.groups()
                        booking_date = f"{y}-{int(m1):02d}-{int(d):02d}"
                    else:
                        booking_date = user_input_date  # assume already 8‑char
            else:
                booking_date = None

            chosen_date = booking_date or str(date.today())
            print(f" Booking for date: {chosen_date}")

            # STEP 2: AI choose doctor (only if no target_doctor)
            doctor_id = doctors[0]["id"]   # if target_doctor exists, this IS that doctor
            if not target_doctor:
                doctors_json = json.dumps(doctors)
                doctor_choice_prompt = f"Doctors: {doctors_json}\nPick BEST doctor_id for symptoms: {user_input}\nReturn ONLY JSON: {{\"doctor_id\": number}}"
                res = model.invoke([
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": doctor_choice_prompt}
                ])
                doctor_id = safe_json_parse(res.content, "doctor_id", doctors[0]["id"])
                print(f"\n AI selected doctor_id: {doctor_id}")

            if not is_valid_doctor_id(doctor_id):
                print("Invalid doctor ID detected; using first valid doctor.")
                doctor_id = doctors[0]["id"]

            # STEP 3: check availability
            slots = check_availability(doctor_id, booking_date)

            if not slots:
                print("\n No slots for selected doctor. Searching other doctors...")
                
                doctors = find_doctors(spec)
                doctors = [d for d in doctors if d["id"] != doctor_id]
                found = False
                for doc in doctors:
                    alt_slots = check_availability(doc["id"], booking_date)   # use same date
                    if alt_slots:
                        doctor_id = doc["id"]
                        slots = alt_slots
                        found = True
                        print(f" Switched to Doctor ID {doctor_id}")
                        break
                
                if not found:
                    print("\n Sorry, no doctors available at the moment.")
                    continue

            # STEP 4: book appointment
            slot_id = None
            if slots:
                slot_prompt = f"""
    Slots: {json.dumps(slots)}

    Pick BEST slot_id from available slots.
    Return ONLY JSON: {{"slot_id": number}}
                """
                res = model.invoke([
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": slot_prompt}
                ])
                slot_id = safe_json_parse(res.content, "slot_id", None)

            if slot_id is None:
                print(" No valid slot found.")
                continue

            booking = book_appointment(patient_name, doctor_id, slot_id, user_input)
            if not isinstance(booking, dict):
                booking = {"appointment_id": booking}

            # STEP 5: confirmation
            print("\n CONFIRMATION:", get_confirmation(booking["appointment_id"]))
            save_session(patient_name, user_input, doctor_id, slot_id, booking["appointment_id"])
            print(f"\n Session complete!")

        # 3. NON-MEDICAL BRANCH
        else:
            print("\n I'm sorry, I can only help with medical bookings or cancellations.")
# -----------------------------
# RUN
# -----------------------------
if __name__ == "__main__":
    run_agent()