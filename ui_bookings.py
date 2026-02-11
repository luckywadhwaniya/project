import streamlit as st
import database
import json
import time 
import flights
import hotels
import transport 
import ui_transport 

# ==========================================
# 1. SMART DATA EXTRACTOR
# ==========================================
def smart_get(data, keys_to_try, default="N/A"):
    if not isinstance(data, dict): return default
    data_lower = {k.lower(): v for k, v in data.items()}
    for k in keys_to_try:
        if k.lower() in data_lower: return data_lower[k.lower()]
    return default

def fetch_missing_details(booking_type, details):
    conn = database.get_connection()
    if not conn: return details
    cursor = conn.cursor(dictionary=True)
    
    # ... (Keep existing fetch logic for Flight/Train/Bus) ...
    if booking_type in ['BUS', 'TRAIN']:
        if 'source' in details and 'destination' in details:
            conn.close(); return details
        t_id = details.get('id')
        if t_id:
            table = "trains" if booking_type == 'TRAIN' else "buses"
            try:
                cursor.execute(f"SELECT source, destination, departure_time FROM {table} WHERE id = %s", (t_id,))
                row = cursor.fetchone()
                if row:
                    details['source'] = row['source']
                    details['destination'] = row['destination']
                    if 'travel_date' not in details or details['travel_date'] == 'N/A':
                        details['travel_date'] = str(row['departure_time'])
            except: pass

    elif booking_type == 'FLIGHT':
        # ... (Keep existing flight fetch logic) ...
        if isinstance(details, list) and len(details) > 0:
            if 'source' not in details[0]:
                f_id = details[0].get('id')
                cursor.execute("SELECT source, destination, departure_time, airline FROM flights WHERE id=%s", (f_id,))
                row = cursor.fetchone()
                if row:
                    details[0]['source'] = row['source']
                    details[0]['destination'] = row['destination']
                    details[0]['departure_time'] = str(row['departure_time'])
                    if 'airline' not in details[0]: details[0]['airline'] = row['airline']
            if 'destination' not in details[-1]:
                f_id = details[-1].get('id')
                cursor.execute("SELECT source, destination FROM flights WHERE id=%s", (f_id,))
                row = cursor.fetchone()
                if row: details[-1]['destination'] = row['destination']
                    
        elif isinstance(details, dict):
            if 'source' not in details:
                f_id = details.get('flight_id') or details.get('id')
                if f_id:
                    cursor.execute("SELECT source, destination, departure_time, airline FROM flights WHERE id=%s", (f_id,))
                    row = cursor.fetchone()
                    if row:
                        details['source'] = row['source']
                        details['destination'] = row['destination']
                        details['departure_time'] = str(row['departure_time'])
                        if 'airline' not in details: details['airline'] = row['airline']
    conn.close()
    return details

# ==========================================
# 2. CANCELLATION
# ==========================================
def cancel_booking(booking_id, booking_type):
    user_id = st.session_state['user']['id']
    if booking_type == 'FLIGHT': return flights.cancel_flight_booking(booking_id, user_id)
    elif booking_type == 'HOTEL': return hotels.cancel_hotel_booking(booking_id, user_id)
    elif booking_type in ['BUS', 'TRAIN']: return transport.cancel_transport_booking(booking_id, user_id)
    elif "PACKAGE" in booking_type:  # Covers 'MMT-PACKAGE'
        conn = database.get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT total_price FROM bookings WHERE id=%s", (booking_id,))
        res = cursor.fetchone()
        if res:
            amt = float(res['total_price'])
            cursor.execute("UPDATE bookings SET status='CANCELLED', refund_amount=%s WHERE id=%s", (amt, booking_id))
            cursor.execute("UPDATE users SET wallet_balance = wallet_balance + %s WHERE id=%s", (amt, user_id))
            conn.commit(); conn.close()
            return True, f"Package Cancelled. ₹{amt} refunded."
        conn.close(); return False, "Booking not found"
    return False, "Unknown booking type"

# ==========================================
# 3. RENDER CARD (FIXED TITLE & PASSENGERS)
# ==========================================
def render_booking_card(b):
    b_type = b['booking_type']
    status = b['status']
    try: raw_details = json.loads(b['details'])
    except: raw_details = {}
    details = fetch_missing_details(b_type, raw_details)
    
    status_color = "green" if status == "CONFIRMED" else "red"
    
    # --- FIX 1: CLEAN TITLE ---
    display_title = b_type.replace("MMT-", "")  # Converts 'MMT-PACKAGE' -> 'PACKAGE'
    
    icon = "🎫"
    if "FLIGHT" in b_type: icon = "✈️"
    elif "HOTEL" in b_type: icon = "🏨"
    elif "TRAIN" in b_type: icon = "🚆"
    elif "BUS" in b_type: icon = "🚌"
    elif "PACKAGE" in b_type: icon = "📦"

    with st.container():
        st.markdown(f"""
        <div style="border:1px solid #ddd; border-radius:10px; padding:15px; margin-bottom:10px;">
            <div style="display:flex; justify-content:space-between;">
                <h3>{icon} {display_title}</h3>
                <h3 style="color:{status_color}">{status}</h3>
            </div>
        """, unsafe_allow_html=True)
        c1, c2, c3 = st.columns([2, 2, 1])
        
        with c1:
            if "FLIGHT" in b_type:
                flight_data = details[0] if isinstance(details, list) and len(details) > 0 else details
                last_flight = details[-1] if isinstance(details, list) and len(details) > 0 else details
                f_name = smart_get(flight_data, ['airline', 'flight_name'], 'Flight')
                src = smart_get(flight_data, ['source', 'from', 'origin'])
                dst = smart_get(last_flight, ['destination', 'to', 'dest'])
                date = smart_get(flight_data, ['departure_time', 'dep_time', 'date'])
                st.write(f"**{f_name}**")
                st.write(f"📍 {src} ➝ {dst}")
                st.caption(f"📅 {date}")
            elif "HOTEL" in b_type:
                h_data = details.get('hotel', details) 
                name = smart_get(h_data, ['name', 'hotel_name'])
                city = smart_get(h_data, ['city', 'location'])
                cin = smart_get(h_data, ['check_in', 'checkin'])
                st.write(f"**{name}** ({city})")
                st.write(f"📅 Check-in: {cin}")
            elif b_type in ["TRAIN", "BUS"]:
                t_name = smart_get(details, ['transport_name', 'name'])
                t_date = smart_get(details, ['travel_date', 'date', 'journey_date'])
                p_class = smart_get(details, ['class', 'seat_type'])
                st.write(f"**{t_name}**")
                st.write(f"📅 Date: {t_date}")
                st.caption(f"🎟️ Class: {p_class}")
            elif "PACKAGE" in b_type:
                dest = smart_get(details, ['destination', 'city'])
                pkg_name = details.get('pkg_name', 'Standard')
                st.write(f"**Trip to {dest}**")
                st.caption(f"📦 Type: {pkg_name} Package")

        with c2:
            st.write(f"💰 Total: ₹{b['total_price']:,.2f}")
            
            # --- FIX 2: CORRECT PASSENGER COUNT FOR PACKAGES ---
            count = 1
            if isinstance(details, dict):
                # Priority 1: Direct 'passengers_count' (Used in Planner Step 4)
                if 'passengers_count' in details:
                    count = details['passengers_count']
                # Priority 2: List length (Used in Flights)
                elif 'passengers' in details and isinstance(details['passengers'], list):
                    count = len(details['passengers'])
                elif 'passenger_info' in details and isinstance(details['passenger_info'], list):
                    count = len(details['passenger_info'])
            
            elif isinstance(details, list) and len(details) > 0:
                # Round trip flights
                first = details[0]
                if 'passengers_count' in first:
                    count = first['passengers_count']
                elif 'passengers' in first and isinstance(first['passengers'], list):
                    count = len(first['passengers'])
            
            st.write(f"👥 Passengers: {count}")

        with c3:
            if status == "CONFIRMED":
                if b_type in ["TRAIN", "BUS"]:
                     try:
                        pnr = f"PNR{b['id']}X"
                        pdf_data = ui_transport.generate_professional_pdf(pnr, details)
                        st.download_button("⬇️ Ticket", pdf_data, f"Ticket_{b['id']}.pdf", "application/pdf", key=f"dl_{b['id']}")
                     except: pass
                
                # Show Itinerary Button for Packages
                if "PACKAGE" in b_type:
                    with st.expander("View Itinerary"):
                        itinerary = details.get('itinerary', [])
                        for day in itinerary:
                            st.markdown(f"**Day {day.get('day')}: {day.get('title')}**")
                            st.caption(day.get('details'))
                            
                if st.button("Cancel", key=f"btn_cncl_{b['id']}", type="primary"):
                    ok, msg = cancel_booking(b['id'], b_type)
                    if ok: st.success(msg); time.sleep(1); st.rerun()
                    else: st.error(msg)
        st.markdown("</div>", unsafe_allow_html=True)

# ==========================================
# 4. MAIN PAGE
# ==========================================
def show_page():
    st.title("📂 My Bookings")
    # ... (Keep existing Main Page logic exactly the same) ...
    conn = database.get_connection()
    user_id = st.session_state['user']['id']
    
    if conn:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT wallet_balance FROM users WHERE id = %s", (user_id,))
        res = cur.fetchone()
        if res: st.session_state['user']['wallet_balance'] = float(res['wallet_balance'])
        conn.close()

    st.info(f"💰 **Wallet Balance: ₹{st.session_state['user'].get('wallet_balance', 0.0):,.2f}**")

    conn = database.get_connection()
    if not conn: st.error("DB Connection Failed"); return
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM bookings WHERE user_id = %s ORDER BY booking_date DESC", (user_id,))
    all_bookings = cursor.fetchall()
    conn.close()

    if not all_bookings: st.warning("No bookings found."); return

    tab1, tab2 = st.tabs(["📅 Upcoming", "📜 History"])
    with tab1:
        for b in all_bookings:
            if b['status'] == 'CONFIRMED': render_booking_card(b)
    with tab2:
        for b in all_bookings:
            if b['status'] != 'CONFIRMED': render_booking_card(b)