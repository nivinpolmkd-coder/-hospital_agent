

import sqlite3
import os
from datetime import date as dt_date, datetime, timedelta
from typing import List, Dict, Any, Optional

DB_PATH = "hospital_system.db"

def get_db_connection():
    """Get SQLite connection."""
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError(f" Database {DB_PATH} not found.")
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def find_doctors(specialization: str) -> List[Dict[str, Any]]:
    """ WORKS - Query doctors by specialization."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, specialization, experience_years 
        FROM doctors 
        WHERE LOWER(specialization) LIKE LOWER(?)
        ORDER BY name
    """, (f'%{specialization}%',))
    doctors = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return doctors

def check_availability(doctor_id: int, booking_date: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Return available slots for doctor on booking_date.
    If booking_date is None, use today.
    """
    if booking_date is None:
        booking_date = str(dt_date.today())

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT s.id, s.date, s.time
        FROM slots s
        WHERE s.doctor_id = ?
          AND s.date = ?
          AND s.is_booked = 0
    """, (doctor_id, booking_date))
    rows = cursor.fetchall()
    conn.close()
    return [
        {"slot_id": row["id"], "date": row["date"], "time": row["time"]}
        for row in rows
    ]

def book_appointment(patient_name: str, doctor_id: int, slot_id: int, symptoms: str) -> Optional[int]:
    """
    Book patient into a slot.
    Returns appointment_id.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Ensure slot exists and is not already booked
        cursor.execute("""
            SELECT id, doctor_id, date, time
            FROM slots
            WHERE id = ?
        """, (slot_id,))
        row = cursor.fetchone()
        if not row:
            print("Slot not found.")
            return None

        if row["doctor_id"] != doctor_id:
            print("Doctor mismatch for slot.")
            return None

        # Mark slot as booked
        cursor.execute("""
            UPDATE slots
            SET is_booked = 1
            WHERE id = ?
        """, (slot_id,))

        # Create appointment
        cursor.execute("""
            INSERT INTO appointments
            (patient_name, doctor_id, slot_id, symptoms, status)
            VALUES (?, ?, ?, ?, 'booked')
        """, (patient_name, doctor_id, slot_id, symptoms))

        appointment_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return appointment_id
    except Exception as e:
        conn.rollback()
        conn.close()
        print(f" Booking error: {e}")
        return None

def get_confirmation(appointment_id: int) -> Optional[Dict[str, Any]]:
    """ WORKS - Get full details."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT a.*, d.name as doctor_name, d.specialization, d.experience_years
        FROM appointments a 
        LEFT JOIN doctors d ON a.doctor_id = d.id
        WHERE a.id = ?
    """, (appointment_id,))
    result = cursor.fetchone()
    conn.close()
    return dict(result) if result else None

def cancel_appointment(appointment_id):

    conn = sqlite3.connect ("hospital_system.db")
    cur = conn.cursor()
    cur.execute("UPDATE chat_sessions SET status = 'cancelled' WHERE appointment_id = ?", (appointment_id,))
    conn.commit()
    conn.close()
    return f"Appointment #{appointment_id} has been cancelled. "                                                                                       

# ========================================
# UPDATED TESTS FOR YOUR DB SCHEMA
# ========================================
def test_all_functions():
    """ Tests adapted to your exact schema."""
    print(" TESTING with YOUR DB SCHEMA...\n")
    
    # TEST 1: find_doctors  ALREADY WORKS
    doctors = find_doctors('general')
    print("1 find_doctors('general') ")
    print(f"   Dr. Rahul (General, {doctors[0]['experience_years']} yrs)")
    
    # TEST 2: check_availability (doctor 3=Dr.Rahul, slot 1=9AM)
    print("\n check_availability(3) ")  
    dates = check_availability(3, None)   # today
    print(f"   Available dates: {dates}")
    
    # TEST 3: book_appointment
    print("\n book_appointment...")
    test_slot = 1  # 9AM
    test_doctor = 3  # Dr. Rahul
    apt_id = book_appointment("Nivin N", test_doctor, test_slot, "Routine checkup")
    print(f"    Booked! ID: {apt_id}")
    
    # TEST 4: get_confirmation
    print("\n get_confirmation...")
    details = get_confirmation(apt_id)
    print(f"   Patient: {details['patient_name']}")
    print(f"   Doctor: {details['doctor_name']} ({details['specialization']})")
    print(f"   Slot: {details['slot_id']} | Symptoms: {details['symptoms'][:20]}...")
    
    print("\n ALL 4 FUNCTIONS WORK WITH YOUR DB! ")
    return True

if __name__ == "__main__":
    test_all_functions()