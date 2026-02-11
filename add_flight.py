import mysql.connector
import random
from datetime import datetime, timedelta

# --- DATABASE CONFIGURATION ---
DB_CONFIG = {
    "host": "127.0.0.1",
    "user": "root",
    "password": "", 
    "database": "smart_trip_db",
    "use_pure": True
}

def add_distributed_flights():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Date Range: Feb 8 to March 8
        start_date = datetime(2026, 2, 8)
        end_date = datetime(2026, 3, 8)
        
        airlines = [
            ("IndiGo", "6E"), ("Air India", "AI"), ("Vistara", "UK"), 
            ("SpiceJet", "SG"), ("Akasa Air", "QP")
        ]

        flight_entries = []
        current_date = start_date

        print(f"🚀 Generating 10 flights per day for Ahmedabad ➔ Goa...")

        # Loop through each day
        while current_date <= end_date:
            for i in range(10): # Exactly 10 flights per day
                airline_name, code = random.choice(airlines)
                flight_no = f"{code}-{random.randint(100, 999)}"
                
                # Spread timings throughout the day (Morning to Night)
                # 6 AM to 11 PM range
                dep_time = current_date.replace(hour=random.randint(6, 22), minute=random.choice([0, 15, 30, 45]))
                arr_time = dep_time + timedelta(minutes=random.randint(95, 125))
                
                price = random.randint(3800, 7500)
                seats = random.randint(100, 180)

                flight_entries.append((
                    airline_name, flight_no, "Ahmedabad", "Goa", dep_time, arr_time, price, seats
                ))
            
            current_date += timedelta(days=1)

        # Bulk Insert
        query = """
            INSERT INTO flights 
            (airline, flight_number, source, destination, departure_time, arrival_time, base_price, seats_available)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.executemany(query, flight_entries)
        conn.commit()
        
        print(f"✅ Success! Added {cursor.rowcount} flights total (10 per day).")
        
    except mysql.connector.Error as err:
        print(f"❌ Error: {err}")
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()

if __name__ == "__main__":
    add_distributed_flights()