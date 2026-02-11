import database
import json
import random
import string
import datetime
from datetime import datetime as dt, timedelta

# --- 1. FETCH CITIES FROM DB ---
def get_unique_cities():
    """Fetches list of cities from the DB locations table."""
    conn = database.get_connection()
    if not conn: return []
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT city_name FROM locations ORDER BY city_name")
        return [row[0] for row in cursor.fetchall()]
    except: return []
    finally: conn.close()

# --- 2. HELPER: GET BOOKED SEATS ---
def get_booked_seats(transport_id, travel_date, mode="BUS"):
    """
    Queries the bookings table to find which seats are already occupied
    for a specific transport ID on a specific date.
    """
    conn = database.get_connection()
    if not conn: return []
    
    occupied_seats = []
    try:
        cursor = conn.cursor(dictionary=True)
        # We need to filter bookings by transport_id AND date
        # Since 'details' is JSON, we fetch rows where id matches, then filter date in python for simplicity
        # (Ideal way is JSON_EXTRACT in SQL, but this is safer for compatibility)
        query = f"SELECT details FROM bookings WHERE booking_type = %s AND status = 'CONFIRMED'"
        cursor.execute(query, (mode,))
        rows = cursor.fetchall()
        
        target_date_str = travel_date.strftime("%Y-%m-%d")
        
        for r in rows:
            try:
                data = json.loads(r['details'])
                # Check if this booking is for the same bus/train ID
                if str(data.get('id')) == str(transport_id):
                   
                    booked_date = data.get('travel_date')
                    if booked_date == target_date_str:
                        occupied_seats.extend(data.get('seat_numbers', []))
            except: pass
            
    except Exception as e: print(f"Seat Fetch Error: {e}")
    finally: conn.close()
    
    return occupied_seats

# --- 3. SEARCH LOGIC ---
def search_trains(source, destination, date_obj):
    conn = database.get_connection()
    if not conn: return []
    results = []
    try:
        cursor = conn.cursor(dictionary=True)
        
        # TIME FILTERING: If today, filter out trains departing in next 2 hours or passed
        time_filter = ""
        current_time = datetime.datetime.now()
        is_today = date_obj == current_time.date()
        
        query = "SELECT * FROM trains WHERE source = %s AND destination = %s"
        cursor.execute(query, (source, destination))
        rows = cursor.fetchall()
        
        for r in rows:
            # Combine requested date with DB time
            dep_dt = datetime.datetime.combine(date_obj, (datetime.datetime.min + r['departure_time']).time())
            arr_dt = datetime.datetime.combine(date_obj, (datetime.datetime.min + r['arrival_time']).time())
            if arr_dt < dep_dt: arr_dt += timedelta(days=1)
            
            # Apply 2 Hour Buffer for Today's bookings
            if is_today:
                if dep_dt < (current_time + timedelta(hours=2)):
                    continue # Skip this train
            
            results.append({
                "id": r['id'],
                "number": r['train_number'],
                "name": r['train_name'],
                "source": r['source'],
                "destination": r['destination'],
                "departure_time": dep_dt,
                "arrival_time": arr_dt,
                "duration": r['duration_hours'],
                "seats_available": r['seats_available'], # General availability count
                # Map specific class prices
                "prices": {
                    "GN": float(r['price_sl']),  # General/Sleeper
                    "3A": float(r['price_3a']),
                    "2A": float(r['price_2a']),
                    "1A": float(r['price_1a'])
                }
            })
    except Exception as e: print(f"Train Search Error: {e}")
    finally: conn.close()
    return results

def search_buses(source, destination, date_obj):
    conn = database.get_connection()
    if not conn: return []
    results = []
    try:
        cursor = conn.cursor(dictionary=True)
        query = "SELECT * FROM buses WHERE source = %s AND destination = %s"
        cursor.execute(query, (source, destination))
        rows = cursor.fetchall()
        
        current_time = datetime.datetime.now()
        is_today = date_obj == current_time.date()

        for r in rows:
            dep_dt = datetime.datetime.combine(date_obj, (datetime.datetime.min + r['departure_time']).time())
            arr_dt = datetime.datetime.combine(date_obj, (datetime.datetime.min + r['arrival_time']).time())
            if arr_dt < dep_dt: arr_dt += timedelta(days=1)
            
            # Apply 2 Hour Buffer
            if is_today:
                if dep_dt < (current_time + timedelta(hours=2)):
                    continue 

            results.append({
                "id": r['id'],
                "operator": r['operator_name'],
                "type": r['bus_type'],
                "source": r['source'],
                "destination": r['destination'],
                "departure_time": dep_dt,
                "arrival_time": arr_dt,
                "duration": r['duration_hours'],
                "price": float(r['price']),
                "rating": float(r['rating']),
                # We calculate real seats available based on blocked list later in UI
                "total_capacity": 40 # Standard bus size
            })
    except Exception as e: print(f"Bus Search Error: {e}")
    finally: conn.close()
    return results

# --- 4. BOOKING LOGIC ---
def generate_pnr():
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=10))

def book_transport_ticket(user_id, booking_meta):
    conn = database.get_connection()
    if not conn: return False, "DB Error"
    
    try:
        cursor = conn.cursor(dictionary=True)
        mode = booking_meta.get("mode") 
        transport_id = booking_meta.get("id")
        seats_to_book = booking_meta.get("seat_numbers", []) # List like ['1A', '2B'] or just []
        travel_date = booking_meta.get("travel_date")

        # 1. DOUBLE CHECK AVAILABILITY (Prevent Race Condition)
        if mode == "BUS":
            already_booked = get_booked_seats(transport_id, datetime.datetime.strptime(travel_date, "%Y-%m-%d").date(), "BUS")
            # Check intersection
            overlap = set(seats_to_book) & set(already_booked)
            if overlap:
                return False, f"Seats {', '.join(overlap)} were just booked by someone else!"
        
        # 2. Handle Wallet
        pay_info = booking_meta.get("payment", {})
        wallet_used = pay_info.get("wallet_used", 0)
        total_price = pay_info.get("final_amount", 0)
        
        if wallet_used > 0:
            # Re-verify balance
            cursor.execute("SELECT wallet_balance FROM users WHERE id = %s", (user_id,))
            user_row = cursor.fetchone()
            if not user_row or user_row['wallet_balance'] < wallet_used:
                 return False, "Insufficient wallet balance (updated just now)."
            
            cursor.execute("UPDATE users SET wallet_balance = wallet_balance - %s WHERE id = %s", (wallet_used, user_id))

        # 3. Create Booking
        pnr = generate_pnr()
        details_json = json.dumps(booking_meta, default=str)
        cursor.execute("INSERT INTO bookings (user_id, booking_type, details, total_price, status) VALUES (%s, %s, %s, %s, 'CONFIRMED')", 
                       (user_id, mode, details_json, total_price))
        
        # 4. Decrease Generic Counter (Optional, mainly for Train GN class or quick stats)
        # For Bus, the source of truth is now the `bookings` table via `get_booked_seats`, 
        # but we keep this for legacy or quick filters.
        table = "trains" if mode == "TRAIN" else "buses"
        cursor.execute(f"UPDATE {table} SET seats_available = seats_available - %s WHERE id = %s", (len(booking_meta['passengers']), transport_id))
        
        conn.commit()
        return True, pnr
    except Exception as e:
        return False, str(e)
    finally: conn.close()
# --- NEW FUNCTION: CANCEL TRANSPORT BOOKING ---
def cancel_transport_booking(booking_id, user_id):
    """
    Cancels a bus/train booking, refunds wallet, and frees up seats.
    """
    conn = database.get_connection()
    if not conn: return False, "DB Error"
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM bookings WHERE id = %s AND user_id = %s", (booking_id, user_id))
        booking = cursor.fetchone()
        
        if not booking or booking['status'] == 'CANCELLED':
            conn.close()
            return False, "Booking not found or already cancelled."
        
        # 1. Parse Details to get seats/transport info
        details = json.loads(booking['details'])
        mode = details.get('mode', 'BUS') # TRAIN or BUS
        transport_id = details.get('id')
        passengers_count = len(details.get('passengers', []))
        
        # 2. Calculate Refund
        total_paid = float(booking['total_price'])
        # Simple policy: 85% refund standard
        refund_amount = total_paid * 0.85
        
        # 3. Update Tables
        # A. Mark Booking Cancelled
        cursor.execute("UPDATE bookings SET status='CANCELLED', refund_amount=%s WHERE id=%s", (refund_amount, booking_id))
        
        # B. Refund Wallet
        cursor.execute("UPDATE users SET wallet_balance = wallet_balance + %s WHERE id=%s", (refund_amount, user_id))
        
        # C. Increase Available Seats in Master Table
        table_name = "trains" if mode == "TRAIN" else "buses"
        if transport_id:
            cursor.execute(f"UPDATE {table_name} SET seats_available = seats_available + %s WHERE id = %s", (passengers_count, transport_id))
            
        conn.commit()
        conn.close()
        return True, f"Ticket Cancelled. ₹{refund_amount:,.2f} refunded to Wallet."
        
    except Exception as e:
        conn.close()
        return False, f"Cancellation Error: {e}"