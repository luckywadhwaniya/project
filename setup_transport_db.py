import mysql.connector
import random
import datetime

# --- CONFIGURATION ---
DB_CONFIG = {
    "host": "127.0.0.1",
    "user": "root",
    "password": "",
    "database": "smart_trip_db"
}

# --- 1. COMPREHENSIVE GUJARAT LIST ---
GUJARAT_CITIES = [
    "Ahmedabad", "Surat", "Vadodara", "Rajkot", "Bhavnagar", "Jamnagar", "Junagadh", "Gandhinagar", "Anand", "Navsari",
    "Morbi", "Nadiad", "Surendranagar", "Bharuch", "Mehsana", "Bhuj", "Porbandar", "Palanpur", "Valsad", "Vapi",
    "Gondal", "Veraval", "Godhra", "Patan", "Kalol", "Dahod", "Botad", "Amreli", "Deesa", "Jetpur",
    "Dhoraji", "Una", "Bhachau", "Thangadh", "Halol", "Khambhat", "Anjar", "Wadhwan", "Ankleshwar", "Savarkundla",
    "Keshod", "Mahuva", "Visnagar", "Dhrangadhra", "Kadi", "Bavla", "Mundra", "Petlad", "Kapadvanj", "Sihor",
    "Modasa", "Lunawada", "Siddhpur", "Jambusar", "Mangrol", "Vyara", "Radhanpur", "Palitana", "Limbdi", "Mandvi",
    "Dholka", "Harij", "Upleta", "Dhari", "Songadh", "Talaja", "Idar", "Dwarka", "Somnath", "Statue of Unity",
    "Maninagar", "Sabarmati", "Vatva", "Chandlodiya" # Specific Ahmedabad areas/stations
]

# Major Indian Cities for Connectivity
REST_OF_INDIA = [
    "Delhi", "Mumbai", "Bangalore", "Chennai", "Kolkata", "Hyderabad", "Pune", "Jaipur", "Udaipur", "Jodhpur",
    "Indore", "Bhopal", "Goa", "Nasik", "Nagpur", "Haridwar", "Varanasi", "Lucknow", "Amritsar"
]

ALL_CITIES = sorted(list(set(GUJARAT_CITIES + REST_OF_INDIA)))

# Specific Hubs within Gujarat to ensure connectivity
GUJARAT_HUBS = ["Ahmedabad", "Surat", "Vadodara", "Rajkot"]

TRAIN_TYPES = ["Superfast", "Shatabdi", "Intercity", "Saurashtra Mail", "Kutch Express", "Vande Bharat", "Passenger", "MEMU"]
BUS_OPERATORS = ["GSRTC (Gurjarnagari)", "GSRTC (Volvo)", "Patel Travels", "Eagle Travels", "Neeta Travels", "Shree Sahjanand", "Paavan Travels"]
BUS_TYPES = ["Volvo AC Sleeper", "Non-AC Seater", "AC Seater", "Bharat Benz Sleeper", "Electric Bus"]

def get_connection():
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except mysql.connector.Error as err:
        print(f"❌ Connection Error: {err}")
        return None

def setup_database():
    conn = get_connection()
    if not conn: return
    cursor = conn.cursor()

    print("🔧 Setting up Database Schema...")
    
    # 1. Locations Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS locations (
            id INT AUTO_INCREMENT PRIMARY KEY,
            city_name VARCHAR(100) UNIQUE NOT NULL
        )
    """)

    # 2. Trains Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trains (
            id INT AUTO_INCREMENT PRIMARY KEY,
            train_number VARCHAR(10),
            train_name VARCHAR(100),
            source VARCHAR(100),
            destination VARCHAR(100),
            departure_time TIME,
            arrival_time TIME,
            duration_hours VARCHAR(20),
            price_sl DECIMAL(10,2),
            price_3a DECIMAL(10,2),
            price_2a DECIMAL(10,2),
            price_1a DECIMAL(10,2),
            seats_available INT DEFAULT 300
        )
    """)

    # 3. Buses Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS buses (
            id INT AUTO_INCREMENT PRIMARY KEY,
            operator_name VARCHAR(100),
            bus_type VARCHAR(100),
            source VARCHAR(100),
            destination VARCHAR(100),
            departure_time TIME,
            arrival_time TIME,
            duration_hours VARCHAR(20),
            price DECIMAL(10,2),
            rating DECIMAL(2,1),
            seats_available INT DEFAULT 45
        )
    """)
    conn.commit()

    # --- CLEAR OLD DATA (OPTIONAL) ---
    # cursor.execute("TRUNCATE TABLE locations")
    # cursor.execute("TRUNCATE TABLE trains")
    # cursor.execute("TRUNCATE TABLE buses")

    # --- POPULATE LOCATIONS ---
    print(f"🌍 Inserting {len(ALL_CITIES)} cities (Gujarat + India)...")
    city_data = [(city,) for city in ALL_CITIES]
    cursor.executemany("INSERT IGNORE INTO locations (city_name) VALUES (%s)", city_data)
    conn.commit()

    # --- POPULATE ROUTES ---
    print("🚀 Generating Routes (Gujarat Special)...")
    
    train_inserts = []
    bus_inserts = []

    def random_time(start_h=0, end_h=23):
        h = random.randint(start_h, end_h)
        m = random.choice([0, 15, 30, 45])
        return datetime.time(h, m)

    # 1. CONNECT EVERY GUJARAT CITY TO A GUJARAT HUB
    # This ensures no city is isolated. Even "Dhoraji" will have a bus to "Rajkot".
    for city in GUJARAT_CITIES:
        # Pick a geographically relevant hub (simplified logic: connect to nearest 2 hubs)
        hubs_to_connect = random.sample(GUJARAT_HUBS, 2)
        
        for hub in hubs_to_connect:
            if city == hub: continue
            
            # Create bi-directional routes
            for src, dst in [(city, hub), (hub, city)]:
                
                # BUSES (High Frequency)
                for _ in range(random.randint(3, 5)):
                    op = random.choice(BUS_OPERATORS)
                    if "GSRTC" in op: 
                        price_base = 1.5 # Cheap
                    else:
                        price_base = 3.0 # Private
                    
                    dist_factor = random.randint(2, 6) # Approx hours
                    dep = random_time(5, 22)
                    
                    price = dist_factor * 80 * price_base
                    
                    # Arrival calc
                    dep_dt = datetime.datetime.combine(datetime.date.today(), dep)
                    arr_dt = dep_dt + datetime.timedelta(hours=dist_factor)
                    
                    bus_inserts.append((
                        op, random.choice(BUS_TYPES), src, dst, dep, arr_dt.time(), f"{dist_factor}h 00m",
                        price, round(random.uniform(3.5, 4.8), 1), 40
                    ))

                # TRAINS (Medium Frequency)
                for _ in range(random.randint(1, 2)):
                    t_num = str(random.randint(19000, 22999))
                    t_name = f"{src[:4].upper()}-{dst[:4].upper()} {random.choice(TRAIN_TYPES)}"
                    
                    dep = random_time()
                    dur_h = random.randint(2, 8)
                    
                    base_price = dur_h * 45
                    
                    dep_dt = datetime.datetime.combine(datetime.date.today(), dep)
                    arr_dt = dep_dt + datetime.timedelta(hours=dur_h)
                    
                    train_inserts.append((
                        t_num, t_name, src, dst, dep, arr_dt.time(), f"{dur_h}h 15m",
                        base_price, base_price * 3, base_price * 4.5, base_price * 6.5, 
                        random.randint(50, 500)
                    ))

    # 2. CONNECT GUJARAT HUBS TO MAJOR INDIAN CITIES
    # e.g., Ahmedabad -> Mumbai, Surat -> Delhi
    for g_hub in GUJARAT_HUBS:
        for i_city in REST_OF_INDIA:
            # Bi-directional
            for src, dst in [(g_hub, i_city), (i_city, g_hub)]:
                
                # Long Distance Trains
                for _ in range(2):
                    t_num = str(random.randint(12000, 12999)) # Rajdhani/Superfast range
                    t_name = f"{src}-{dst} Express"
                    
                    dep = random_time()
                    dur_h = random.randint(8, 24)
                    
                    base_price = dur_h * 60
                    
                    dep_dt = datetime.datetime.combine(datetime.date.today(), dep)
                    arr_dt = dep_dt + datetime.timedelta(hours=dur_h)
                    
                    train_inserts.append((
                        t_num, t_name, src, dst, dep, arr_dt.time(), f"{dur_h}h 30m",
                        base_price, base_price * 2.8, base_price * 4.0, base_price * 5.5, 
                        random.randint(20, 150)
                    ))

    # Bulk Insert
    print(f"🚆 Inserting {len(train_inserts)} Trains...")
    cursor.executemany("""
        INSERT INTO trains (train_number, train_name, source, destination, departure_time, arrival_time, duration_hours, price_sl, price_3a, price_2a, price_1a, seats_available)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, train_inserts)

    print(f"🚌 Inserting {len(bus_inserts)} Buses...")
    cursor.executemany("""
        INSERT INTO buses (operator_name, bus_type, source, destination, departure_time, arrival_time, duration_hours, price, rating, seats_available)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, bus_inserts)

    conn.commit()
    conn.close()
    print("✅ Database Updated! All Gujarat cities are now connected.")

if __name__ == "__main__":
    setup_database()