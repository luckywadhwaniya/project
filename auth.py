import hashlib
import re
import datetime
import database

def validate_email(email):
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email)


def register_user(email, password):
    if not validate_email(email):
        return False, "Invalid email format."
    
    if len(password) < 6:
        return False, "Password must be at least 6 characters."

    conn = database.get_connection()
    if not conn:
        return False, "Database connection failed."
    
    cursor = conn.cursor()
    
    # Check if user exists
    cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
    if cursor.fetchone():
        conn.close()
        return False, "User already exists with this email."
    
    try:
        cursor.execute("INSERT INTO users (email, password) VALUES (%s, %s)", (email, password))
        conn.commit()
        conn.close()
        return True, "Registration successful!"
    except Exception as e:
        conn.close()
        return False, f"Registration failed: {e}"

def login_user(email, password):
    conn = database.get_connection()
    if not conn:
        return None, "Database connection failed."
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT * FROM users WHERE email = %s AND password = %s", (email, password))
    user = cursor.fetchone()
    
    if user:
        # Update last login
        cursor.execute("UPDATE users SET last_login = NOW() WHERE id = %s", (user['id'],))
        conn.commit()
        conn.close()
        return user, "Login successful!"
    else:
        conn.close()
        return None, "Invalid email or password."
