import requests
import json
import database
from datetime import datetime
import math

# --- CONFIGURATION ---
# REPLACE WITH YOUR PRIVATE KEY FROM SERPAPI.COM
# The previous key was likely exhausted/invalid. 
API_KEY = "7529c7cf19aa51c0bca2b202af1f530e0114c428020c28241330032b386d4fc4" 

# List for Auto-Suggest (kept for reference, though UI now allows text input)
POPULAR_CITIES = [
    "Mumbai", "Delhi", "Bangalore", "Goa", "Jaipur", "Udaipur", "Chennai", 
    "Kolkata", "Hyderabad", "Pune", "Manali", "Shimla", "Rishikesh", "Varanasi",
    "Agra", "Ooty", "Munnar", "Kerala", "Ahmedabad", "Surat", "Amritsar"
]

def get_hotels(city, check_in, check_out, adults=1):
    """
    Fetches hotels from Google Hotels (SerpApi).
    Returns: (list_of_hotels, error_message)
    """
    if not city:
        return [], "Please enter a city name."

    url = "https://serpapi.com/search.json"
    
    params = {
        "engine": "google_hotels",
        "q": f"Hotels in {city}",
        "check_in_date": check_in,
        "check_out_date": check_out,
        "adults": adults,
        "currency": "INR",
        "gl": "in",
        "hl": "en",
        "api_key": API_KEY
    }

    try:
        response = requests.get(url, params=params)
        data = response.json()

        # 1. Check for API Errors explicitly
        if "error" in data:
            return [], f"API Error: {data['error']}"

        clean_hotels = []
        if 'properties' in data:
            for item in data['properties']:
                # Safe Image Extraction
                img = "https://images.unsplash.com/photo-1566073771259-6a8506099945?ixlib=rb-4.0.3&auto=format&fit=crop&w=300&q=80"
                if item.get('images') and len(item['images']) > 0:
                    img = item['images'][0].get('thumbnail', img)

                # Safe Price Extraction
                price_val = 0
                try:
                    raw_price = str(item.get('rate_per_night', {}).get('lowest', '0'))
                    clean_price = ''.join(filter(str.isdigit, raw_price))
                    price_val = int(clean_price) if clean_price else 0
                except:
                    price_val = 0

                if price_val > 0:
                    gps = item.get('gps_coordinates', {})
                    hotel = {
                        "name": item.get('name', 'Unknown Hotel'),
                        "price": price_val,
                        "rating": item.get('overall_rating', 0.0),
                        "reviews": item.get('reviews', 0),
                        "image": img,
                        "link": item.get('link', '#'),
                        "amenities": item.get('amenities', [])[:4],
                        "lat": gps.get('latitude', None),
                        "lon": gps.get('longitude', None)
                    }
                    clean_hotels.append(hotel)
        
        if not clean_hotels:
            return [], "No hotels found. Try changing dates or city."
            
        return clean_hotels, None

    except Exception as e:
        return [], f"System Error: {str(e)}"

def book_hotel(user_id, hotel_data, guest_details, payment_data, total_price):
    """
    Saves the hotel booking to the database and deducts wallet balance if needed.
    """
    conn = database.get_connection()
    if not conn: return False, "Database connection failed"
    cursor = conn.cursor()

    try:
        # 1. Handle Wallet Deduction
        wallet_used = payment_data.get('wallet_used', 0.0)
        if wallet_used > 0:
            cursor.execute("UPDATE users SET wallet_balance = wallet_balance - %s WHERE id = %s", (wallet_used, user_id))

        # 2. Save Booking
        booking_details = {
            "hotel_name": hotel_data['name'],
            "check_in": str(hotel_data['check_in']),
            "check_out": str(hotel_data['check_out']),
            "rooms": hotel_data['rooms'],
            "guests": guest_details,
            "payment": payment_data
        }
        
        cursor.execute("""
            INSERT INTO bookings (user_id, booking_type, details, total_price, status)
            VALUES (%s, 'HOTEL', %s, %s, 'CONFIRMED')
        """, (user_id, json.dumps(booking_details), total_price))
        
        booking_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return True, booking_id

    except Exception as e:
        conn.close()
        return False, str(e)
def cancel_hotel_booking(booking_id, user_id):
    conn = database.get_connection()
    if not conn: return False, "DB Connection Failed"
    cursor = conn.cursor(buffered=True, dictionary=True)

    try:
        # 1. Verify Booking exists and belongs to user
        cursor.execute("SELECT * FROM bookings WHERE id = %s AND user_id = %s", (booking_id, user_id))
        booking = cursor.fetchone()

        if not booking:
            conn.close()
            return False, "Booking not found"
        
        if booking['status'] == 'CANCELLED':
            conn.close()
            return False, "Booking already cancelled"

        # 2. Calculate Refund based on Policy
        # Policy: Free cancellation if > 24h before check-in
        details = json.loads(booking['details'])
        check_in_str = details.get('check_in') # Expected Format YYYY-MM-DD
        
        refund_amount = 0.0
        reason = ""
        total_paid = float(booking['total_price'])
        
        if check_in_str:
            try:
                # Parse check-in date
                check_in_date = datetime.strptime(check_in_str, "%Y-%m-%d")
                # Assume standard Check-in time is 2:00 PM
                check_in_dt = check_in_date.replace(hour=14, minute=0, second=0)
                
                # Calculate hours remaining
                hours_left = (check_in_dt - datetime.now()).total_seconds() / 3600
                
                if hours_left >= 24:
                    refund_amount = total_paid
                    reason = "100% Refund (> 24h notice)"
                else:
                    refund_amount = 0.0
                    reason = "Non-Refundable (< 24h notice)"
            except ValueError:
                # Fallback if date format issues occur, default to full refund for safety
                refund_amount = total_paid
                reason = "Refund Processed"
        else:
            refund_amount = total_paid
            reason = "Refund Processed"

        # 3. Update Database
        # Mark as Cancelled
        cursor.execute("UPDATE bookings SET status='CANCELLED', refund_amount=%s WHERE id=%s", (refund_amount, booking_id))
        
        # Credit Wallet if applicable
        if refund_amount > 0:
            cursor.execute("UPDATE users SET wallet_balance = wallet_balance + %s WHERE id = %s", (refund_amount, user_id))

        conn.commit()
        conn.close()
        return True, f"Booking Cancelled. {reason}. ₹{refund_amount:,.2f} added to Wallet."

    except Exception as e:
        conn.close()
        return False, f"System Error: {str(e)}"