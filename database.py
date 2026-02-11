import mysql.connector
import streamlit as st
import sys

# ==========================================
# 1. CONNECTION HANDLER (CRASH PROOF)
# ==========================================
def get_connection():
    try:
        # We use use_pure=True to force Python mode (bypassing the C-extension crash)
        mydb = mysql.connector.connect(
            host="127.0.0.1",
            user="root",
            password="",      # Default XAMPP password is empty
            database="smart_trip_db",
            port=3306,        # Default MySQL port
            use_pure=True     
        )
        return mydb
    except mysql.connector.Error as err:
        # If database 'smart_trip_db' does not exist, try to create it
        if err.errno == 1049: 
             try:
                print("⚠️ Database not found. Creating 'smart_trip_db'...")
                # Connect without database specified to create it
                temp_conn = mysql.connector.connect(
                    host="127.0.0.1", 
                    user="root", 
                    password="", 
                    port=3306, 
                    use_pure=True # Keep this safe too
                )
                cursor = temp_conn.cursor()
                cursor.execute("CREATE DATABASE smart_trip_db")
                temp_conn.close()
                print("✅ Database created! Retrying connection...")
                return get_connection() # Recursively retry connection
             except mysql.connector.Error as e:
                 st.error(f"❌ Could not create database. Is XAMPP running?\nError: {e}")
                 return None
        else:
            st.error(f"❌ Connection Failed: {err}")
            return None

# ==========================================
# 2. DATABASE INITIALIZATION (TABLES)
# ==========================================
def init_db():
    conn = get_connection()
    if conn:
        try:
            # We explicitly ask for a buffered cursor to avoid "Unread result found" errors
            cursor = conn.cursor(buffered=True)
            
            # 1. Users Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    email VARCHAR(255) UNIQUE NOT NULL,
                    password VARCHAR(255) NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_login DATETIME,
                    wallet_balance DECIMAL(10, 2) DEFAULT 0.00
                )
            """)
            
            # 2. Flights Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS flights (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    airline VARCHAR(100),
                    flight_number VARCHAR(50),
                    source VARCHAR(100),
                    destination VARCHAR(100),
                    departure_time DATETIME,
                    arrival_time DATETIME,
                    base_price DECIMAL(10, 2),
                    seats_available INT
                )
            """)

            # 3. Bookings Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bookings (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT,
                    booking_type VARCHAR(50), 
                    details JSON,
                    total_price DECIMAL(10, 2),
                    booking_date DATETIME DEFAULT CURRENT_TIMESTAMP,
                    status VARCHAR(50) DEFAULT 'CONFIRMED', 
                    refund_amount DECIMAL(10, 2) DEFAULT 0.00,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            """)
            
            # 4. Hotels Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS hotels (
                     id INT AUTO_INCREMENT PRIMARY KEY,
                     name VARCHAR(255),
                     city VARCHAR(100),
                     state VARCHAR(100),
                     rating FLOAT,
                     base_price_per_night DECIMAL(10, 2),
                     amenities TEXT
                )
            """)
            
            # 5. Transport Table (Buses & Trains)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS transport (
                     id INT AUTO_INCREMENT PRIMARY KEY,
                     type VARCHAR(20),
                     name VARCHAR(255),
                     source VARCHAR(100),
                     destination VARCHAR(100),
                     dep_time DATETIME,
                     arr_time DATETIME,
                     base_price DECIMAL(10, 2),
                     seats INT
                )
            """)

            # 6. Saved Passengers (For quicker bookings)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS saved_passengers (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT,
                    name VARCHAR(100),
                    age INT,
                    gender VARCHAR(10),
                    preference VARCHAR(50), 
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            """)
            
            # 7. Groups (For Budget Splitter)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS groups (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100),
                    members JSON, 
                    expenses JSON, 
                    created_by INT
                )
            """)
            
            # --- MIGRATION CHECK (Safety for older databases) ---
            # Checks if 'wallet_balance' exists, if not adds it.
            try:
                cursor.execute("SELECT wallet_balance FROM users LIMIT 1")
                cursor.fetchone() 
            except:
                cursor.execute("ALTER TABLE users ADD COLUMN wallet_balance DECIMAL(10, 2) DEFAULT 0.00")
            
            conn.commit()
            conn.close()
            # print("✅ Database Initialized Successfully") 
        except Exception as e:
            st.error(f"DB Init Error: {e}")

# ==========================================
# 3. HELPER FUNCTIONS
# ==========================================
def get_saved_passengers(user_id):
    conn = get_connection()
    if not conn: return []
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM saved_passengers WHERE user_id = %s", (user_id,))
        return cursor.fetchall()
    except: return []
    finally: conn.close()

def add_saved_passenger(user_id, name, age, gender, pref):
    conn = get_connection()
    if not conn: return False
    try:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO saved_passengers (user_id, name, age, gender, preference) VALUES (%s, %s, %s, %s, %s)", 
                       (user_id, name, age, gender, pref))
        conn.commit()
        return True
    except: return False
    finally: conn.close()