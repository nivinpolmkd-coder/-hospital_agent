# setup_db.py

import sqlite3
from datetime import datetime, timedelta


def setup_db():
    conn = sqlite3.connect("hospital_system.db")
    cursor = conn.cursor()

    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON")

    # -----------------------------
    # Doctors table
    # -----------------------------
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialization TEXT NOT NULL,
            experience_years INTEGER
        )
    ''')

    # -----------------------------
    # Slots table
    # -----------------------------
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doctor_id INTEGER,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            is_booked INTEGER DEFAULT 0,
            FOREIGN KEY (doctor_id) REFERENCES doctors(id)
        )
    ''')

    # -----------------------------
    # Appointments table
    # -----------------------------
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_name TEXT NOT NULL,
            doctor_id INTEGER,
            slot_id INTEGER,
            symptoms TEXT,
            status TEXT DEFAULT 'booked',
            FOREIGN KEY (doctor_id) REFERENCES doctors(id),
            FOREIGN KEY (slot_id) REFERENCES slots(id)
        )
    ''')

    # -----------------------------
    # Insert doctors
    # -----------------------------
    cursor.execute("""
        INSERT OR IGNORE INTO doctors (id, name, specialization, experience_years) VALUES
        (1, 'Dr. Arjun', 'Cardiology', 10),
        (2, 'Dr. Meera', 'Dermatology', 7),
        (3, 'Dr. Rahul', 'General', 5)
    """)

    # -----------------------------
    # Insert slots for 7 days
    # -----------------------------
    today = datetime.now().date()
    for day_offset in range(7):              # 7 days: today → today+6
        date = str(today + timedelta(days=day_offset))
        for doctor_id in [1, 2, 3]:
            for i in range(10):              # 10 slots per doctor
                hour = 9 + i
                if hour < 12:
                    time_slot = f"{hour}:00 AM"
                elif hour == 12:
                    time_slot = "12:00 PM"
                else:
                    time_slot = f"{hour-12}:00 PM"

                cursor.execute("""
                    INSERT INTO slots (doctor_id, date, time, is_booked)
                    VALUES (?, ?, ?, 0)
                """, (doctor_id, date, time_slot))

    # -----------------------------
    conn.commit()
    conn.close()
    print("Database setup completed.")


if __name__ == "__main__":
    setup_db()