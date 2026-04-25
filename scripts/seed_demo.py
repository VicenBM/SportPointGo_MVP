from spg.db import get_connection, init_db, seed_data
from spg.services_refactor.auth import hash_password
from spg.config import COACH_INVITE_CODE
import json

def seed_demo():
    init_db()
    seed_data()
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Clear existing data (optional for demo)
    cursor.execute("DELETE FROM users")
    cursor.execute("DELETE FROM coach_clients")
    cursor.execute("DELETE FROM measurements")
    
    # 2. Add Coach
    coach_pass = hash_password("coach123")
    cursor.execute(
        "INSERT INTO users (email, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
        ("coach@sportpoint.com", coach_pass, "Vicente Coach", "coach")
    )
    coach_id = cursor.lastrowid
    
    # 3. Add Client
    client_pass = hash_password("client123")
    cursor.execute(
        "INSERT INTO users (email, password_hash, full_name, role, goal) VALUES (?, ?, ?, ?, ?)",
        ("client@example.com", client_pass, "Juan Cliente", "client", "Perder peso y ganar músculo")
    )
    client_id = cursor.lastrowid
    
    # 4. Link Coach and Client
    cursor.execute(
        "INSERT INTO coach_clients (coach_id, client_id, status) VALUES (?, ?, ?)",
        (coach_id, client_id, "active")
    )
    
    # 5. Add Initial Measurements for Client
    cursor.execute(
        "INSERT INTO measurements (client_id, weight, waist, hip, fat_pct) VALUES (?, ?, ?, ?, ?)",
        (client_id, 80.5, 90.0, 100.0, 22.5)
    )
    
    # 6. Add a Plan
    cursor.execute(
        "INSERT INTO plans (client_id, coach_id, type, content) VALUES (?, ?, ?, ?)",
        (client_id, coach_id, "workout", "### Rutina de Fuerza A\n- Sentadillas: 3x8\n- Press Militar: 3x10")
    )
    
    conn.commit()
    conn.close()
    print("Demo data seeded successfully!")
    print("Coach: coach@sportpoint.com / coach123")
    print("Client: client@example.com / client123")

if __name__ == "__main__":
    seed_demo()
