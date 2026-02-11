import database
import mysql.connector
from datetime import datetime, timedelta
import random
import json

# --- 1. CONFIGURATION ---
INDIAN_AIRPORTS = {
    "IXA": "Agartala - Maharaja Bir Bikram Airport",
    "AGR": "Agra - Pandit Deen Dayal Upadhyay Airport",
    "AMD": "Ahmedabad - Sardar Vallabhbhai Patel Intl Airport",
    "ATQ": "Amritsar - Sri Guru Ram Dass Jee Intl Airport",
    "IXB": "Bagdogra - Bagdogra International Airport",
    "BLR": "Bangalore - Kempegowda International Airport",
    "BHO": "Bhopal - Raja Bhoj Airport",
    "BBI": "Bhubaneswar - Biju Patnaik International Airport",
    "IXC": "Chandigarh - Shaheed Bhagat Singh International Airport",
    "MAA": "Chennai - Chennai International Airport",
    "CJB": "Coimbatore - Coimbatore International Airport",
    "DED": "Dehradun - Jolly Grant Airport",
    "DEL": "Delhi - Indira Gandhi International Airport",
    "GOI": "Goa - Dabolim Airport",
    "GOX": "Goa - Manohar International Airport (Mopa)",
    "GAU": "Guwahati - Lokpriya Gopinath Bordoloi Intl Airport",
    "HYD": "Hyderabad - Rajiv Gandhi International Airport",
    "IDR": "Indore - Devi Ahilya Bai Holkar Airport",
    "JAI": "Jaipur - Jaipur International Airport",
    "IXJ": "Jammu - Jammu Civil Enclave",
    "JDH": "Jodhpur - Jodhpur Airport",
    "KNU": "Kanpur - Kanpur Airport",
    "COK": "Kochi - Cochin International Airport",
    "CCU": "Kolkata - Netaji Subhash Chandra Bose Intl Airport",
    "IXL": "Leh - Kushok Bakula Rimpochee Airport",
    "LKO": "Lucknow - Chaudhary Charan Singh Intl Airport",
    "IXM": "Madurai - Madurai Airport",
    "BOM": "Mumbai - Chhatrapati Shivaji Maharaj Intl Airport",
    "NAG": "Nagpur - Dr. Babasaheb Ambedkar Intl Airport",
    "PAT": "Patna - Jay Prakash Narayan Airport",
    "IXZ": "Port Blair - Veer Savarkar International Airport",
    "PNQ": "Pune - Pune International Airport",
    "RPR": "Raipur - Swami Vivekananda Airport",
    "IXR": "Ranchi - Birsa Munda Airport",
    "SXR": "Srinagar - Sheikh ul-Alam International Airport",
    "STV": "Surat - Surat International Airport",
    "TRV": "Thiruvananthapuram - Thiruvananthapuram Intl Airport",
    "TIR": "Tirupati - Tirupati Airport",
    "UDR": "Udaipur - Maharana Pratap Airport",
    "BDQ": "Vadodara - Vadodara Airport",
    "VNS": "Varanasi - Lal Bahadur Shastri International Airport",
    "VTZ": "Visakhapatnam - Visakhapatnam Airport"
}

PROMO_CODES = {
    "FLYHIGH20": 0.20,
    "SUMMER10": 0.10, 
    "WELCOME500": 500
}

def get_unique_cities():
    return [f"{name} ({code})" for code, name in sorted(INDIAN_AIRPORTS.items(), key=lambda x: x[1])]

# --- 2. PRICING ENGINE ---
def calculate_dynamic_price(base_price, flight_time, seats_available, total_seats=180):
    price = float(base_price)
    multiplier = 1.0
    if flight_time.weekday() in [4, 6]: multiplier += 0.10
    return round(price * multiplier)

def validate_promo(code):
    code = code.upper().strip()
    if code in PROMO_CODES:
        val = PROMO_CODES[code]
        if val < 1: return "percent", val
        else: return "flat", val
    return None, 0

# --- 3. SEARCH LOGIC ---
def search_flights(source, destination, date_obj):
    conn = database.get_connection()
    if not conn: return []
    cursor = conn.cursor(dictionary=True, buffered=True)
    
    search_date = date_obj if isinstance(date_obj, datetime) else datetime.combine(date_obj, datetime.min.time()).date()
    src_city = source.split(" - ")[0] if " - " in source else source
    dst_city = destination.split(" - ")[0] if " - " in destination else destination

    query = "SELECT * FROM flights WHERE source = %s AND destination = %s AND DATE(departure_time) = %s"
    cursor.execute(query, (src_city, dst_city, search_date))
    results = cursor.fetchall()
    conn.close()
    
    for f in results:
        f['price'] = calculate_dynamic_price(f['base_price'], f['departure_time'], f['seats_available'])
        dur = (f['arrival_time'] - f['departure_time']).seconds // 60
        f['duration_str'] = f"{dur // 60}h {dur % 60}m"
        f['duration_mins'] = dur
        
    return results

# --- 4. BOOKING LOGIC (FIXED) ---
def book_flight(user_id, flight_data, passengers_breakdown, passenger_details_list, total_price, payment_details, use_wallet=False):
    conn = database.get_connection()
    if not conn: return False, "DB Connection Failed"
    cursor = conn.cursor(buffered=True, dictionary=True)
    
    try:
        # 1. Handle List vs ID input
        flight_id = None
        saved_flight_info = {}

        if isinstance(flight_data, list) and len(flight_data) > 0:
            flight_obj = flight_data[0]
            flight_id = flight_obj['id']
            saved_flight_info = flight_obj
        else:
            flight_id = flight_data
            saved_flight_info = {}

        # 2. Validate Seats
        total_seats_needed = passengers_breakdown['adults'] + passengers_breakdown['children']
        
        cursor.execute("SELECT seats_available, flight_number, source, destination, departure_time FROM flights WHERE id = %s", (flight_id,))
        flight_res = cursor.fetchone()
        
        if not flight_res:
            conn.close()
            return False, "Flight not found"
        if flight_res['seats_available'] < total_seats_needed:
            conn.close()
            return False, "Not enough seats"
        
        # 3. Wallet Deduction
        wallet_deduction = 0.0
        payable = total_price
        
        if use_wallet:
            cursor.execute("SELECT wallet_balance FROM users WHERE id = %s", (user_id,))
            user_res = cursor.fetchone()
            curr = float(user_res['wallet_balance']) if user_res else 0.0
            wallet_deduction = min(curr, total_price)
            payable = total_price - wallet_deduction
        
        payment_details['wallet_used'] = wallet_deduction
        payment_details['cash_paid'] = payable
        
        # 4. Prepare JSON Details
        final_source = saved_flight_info.get('source', flight_res['source'])
        final_dest = saved_flight_info.get('destination', flight_res['destination'])
        final_dep = str(saved_flight_info.get('departure_time', flight_res['departure_time']))

        details = {
            "flight_id": flight_id,
            "flight_number": flight_res['flight_number'],
            "source": final_source,
            "destination": final_dest,
            "departure_time": final_dep,
            "passengers_count": total_seats_needed + passengers_breakdown['infants'],
            "breakdown": passengers_breakdown,
            "passengers": passenger_details_list, 
            "payment": payment_details
        }
        
        cursor.execute("""
            INSERT INTO bookings (user_id, booking_type, details, total_price, status)
            VALUES (%s, 'FLIGHT', %s, %s, 'CONFIRMED')
        """, (user_id, json.dumps(details), total_price))
        booking_id = cursor.lastrowid
        
        if wallet_deduction > 0:
            cursor.execute("UPDATE users SET wallet_balance = wallet_balance - %s WHERE id = %s", (wallet_deduction, user_id))
        
        cursor.execute("UPDATE flights SET seats_available = seats_available - %s WHERE id = %s", (total_seats_needed, flight_id))
        
        conn.commit()
        conn.close()
        return True, booking_id
    except Exception as e:
        conn.close()
        return False, str(e)

def cancel_flight_booking(booking_id, user_id):
    conn = database.get_connection()
    if not conn: return False, "DB Error"
    cursor = conn.cursor(dictionary=True, buffered=True)
    
    try:
        cursor.execute("SELECT * FROM bookings WHERE id = %s AND user_id = %s", (booking_id, user_id))
        booking = cursor.fetchone()
        
        if not booking: return False, "Booking not found"
        if booking['status'] == 'CANCELLED': return False, "Already cancelled"
        
        details = json.loads(booking['details'])
        flight_id = details['flight_id']
        
        bd = details.get('breakdown', {'adults': details.get('passengers_count', 1), 'children':0, 'infants':0})
        seats_to_return = bd.get('adults', 1) + bd.get('children', 0)

        cursor.execute("SELECT departure_time FROM flights WHERE id = %s", (flight_id,))
        flight = cursor.fetchone()
        
        total_paid = float(booking['total_price'])
        refund_amt = 0.0
        reason = ""
        
        if flight:
            dep_time = flight['departure_time']
            if isinstance(dep_time, str):
                try: dep_time = datetime.strptime(dep_time, "%Y-%m-%d %H:%M:%S")
                except: dep_time = datetime.now() + timedelta(days=10)
            
            hours_left = (dep_time - datetime.now()).total_seconds() / 3600
            
            if hours_left <= 24:
                refund_amt = 0.0
                reason = "Non-Refundable (< 24h)"
            elif 24 < hours_left <= 96:
                refund_amt = total_paid * 0.50
                reason = "50% Refund (24-96h)"
            else:
                refund_amt = total_paid * 0.90
                reason = "90% Refund (> 96h)"
        else:
            refund_amt = total_paid * 0.90
            reason = "Flight Cancelled"

        cursor.execute("UPDATE bookings SET status='CANCELLED', refund_amount=%s WHERE id=%s", (refund_amt, booking_id))
        cursor.execute("UPDATE users SET wallet_balance = wallet_balance + %s WHERE id = %s", (refund_amt, user_id))
        cursor.execute("UPDATE flights SET seats_available = seats_available + %s WHERE id = %s", (seats_to_return, flight_id))
        
        conn.commit()
        conn.close()
        return True, f"Ticket Cancelled. {reason}. ₹{refund_amt} added to Wallet."
    except Exception as e:
        conn.close()
        return False, str(e)