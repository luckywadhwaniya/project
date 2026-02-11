import streamlit as st
import planner
import flights
import hotels
import database
from datetime import datetime, timedelta
import json

# --- MAPPING CITIES TO AIRPORTS ---
CITY_CODES = {
    "Delhi": "DEL", "Mumbai": "BOM", "Bangalore": "BLR", "Goa": "GOI",
    "Chennai": "MAA", "Kolkata": "CCU", "Hyderabad": "HYD", "Jaipur": "JAI",
    "Udaipur": "UDR", "Dubai": "DXB", "Singapore": "SIN"
}

def get_live_package_data(src_city, dest_city, start_date, days, travelers):
    """
    Fetches REAL flights and hotels with error handling.
    """
    data = {"flight": None, "hotel": None, "flight_price": 0, "hotel_price": 0}
    
    # 1. Fetch Flight
    try:
        src_code = CITY_CODES.get(src_city, "DEL")
        dest_code = CITY_CODES.get(dest_city, "GOI")
        
        if src_code != dest_code:
            f_res = flights.search_flights(src_code, dest_code, start_date)
            if f_res:
                best_flight = min(f_res, key=lambda x: x['price'])
                data["flight"] = best_flight
                data["flight_price"] = best_flight['price']
    except Exception as e:
        print(f"Flight Error: {e}")

    # 2. Fetch Hotel
    try:
        check_out = start_date + timedelta(days=days)
        # Use a fallback search if 'hotels' module fails
        h_res, _ = hotels.get_hotels(dest_city, str(start_date), str(check_out), travelers)
        
        if h_res:
            best_hotel = next((h for h in h_res if h.get('rating', 3) >= 4), h_res[0])
            # Cost logic: Price * Days * Rooms (1 room per 2 people)
            rooms = (travelers + 1) // 2
            total_cost = (best_hotel['price'] * days) * rooms
            data["hotel"] = best_hotel
            data["hotel_price"] = total_cost / travelers # Price per person
        else:
            # Fallback if no live hotels found
            data["hotel"] = {"name": "Standard City Hotel", "rating": 4, "price": 4000}
            data["hotel_price"] = (4000 * days) / 2
            
    except Exception as e:
        print(f"Hotel Error: {e}")
        # Emergency Fallback
        data["hotel"] = {"name": "Comfort Inn", "rating": 3, "price": 3000}
        data["hotel_price"] = 12000

    return data

def show_planner():
    # --- CSS FOR MMT LOOK ---
    st.markdown("""
        <style>
        .mmt-card { background: white; padding: 20px; border-radius: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); margin-bottom: 20px; border: 1px solid #e7e7e7; }
        .price-box { border: 2px solid #ddd; border-radius: 8px; padding: 15px; cursor: pointer; transition: 0.3s; text-align: left; }
        .price-box:hover { border-color: #0084FF; background: #f0f8ff; }
        .price-box.selected { background: #E5F3FF; border-color: #0084FF; box-shadow: 0 0 10px rgba(0,132,255,0.2); }
        .big-price { font-size: 22px; font-weight: bold; color: #000; }
        .day-circle { background: #ff4b4b; color: white; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: bold; margin-right: 10px; }
        </style>
    """, unsafe_allow_html=True)

    st.title("🏝️ Smart Holiday Planner")

    # --- SECTION 1: SEARCH ---
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns(4)
        src = c1.selectbox("Starting From", ["Delhi", "Mumbai", "Bangalore", "Chennai", "Kolkata"])
        dest = c2.selectbox("Going To", ["Goa", "Jaipur", "Dubai", "Singapore", "Udaipur", "Kerala"])
        date = c3.date_input("Start Date", min_value=datetime.today())
        travelers = c4.number_input("Travelers", 1, 10, 2)
        
        if st.button("SEARCH PACKAGES", type="primary", use_container_width=True):
            with st.spinner("Fetching Live Flights, Hotels & AI Itinerary..."):
                # 1. Get Live Data
                pkg_data = get_live_package_data(src, dest, date, 5, travelers)
                st.session_state['pkg_data'] = pkg_data
                
                # 2. Get AI Plan
                plan, _ = planner.generate_trip_plan(dest, 5, travelers, "Leisure, Sightseeing")
                st.session_state['mmt_plan'] = plan
                
                # 3. Save Context
                st.session_state['user_selection'] = {'src': src, 'dest': dest, 'date': date, 'pax': travelers}
                
                # 4. Default Toggle State
                st.session_state['flight_option'] = "With Flight"

    # --- SECTION 2: RESULTS (Only show if data exists) ---
    if 'mmt_plan' in st.session_state and 'pkg_data' in st.session_state:
        plan = st.session_state['mmt_plan']
        data = st.session_state['pkg_data']
        sel = st.session_state['user_selection']
        
        # Prices
        base_hotel_cost = data['hotel_price'] + 5000 # Buffer for activities
        price_no_flight = base_hotel_cost
        price_with_flight = base_hotel_cost + data['flight_price']
        
        # --- HEADER ---
        st.markdown(f"## {plan.get('trip_title', 'Trip Plan')}")
        st.caption(f"5 Days Trip to {sel['dest']} | {sel['pax']} Travelers")
        
        # --- TOGGLE CARDS ---
        col1, col2 = st.columns(2)
        
        # Logic to handle toggle clicks
        def set_option(opt):
            st.session_state['flight_option'] = opt

        # 1. Without Flight Card
        with col1:
            active = "selected" if st.session_state['flight_option'] == "Without Flight" else ""
            st.markdown(f"""
            <div class='price-box {active}'>
                <div style='color:#666; font-size:12px;'>Starting from <b>{sel['dest']}</b></div>
                <div style='font-weight:bold; font-size:16px;'>Without Flight</div>
                <div class='big-price'>₹{int(price_no_flight):,}</div>
                <div style='font-size:10px; color:#888;'>per person</div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Select: No Flight", key="btn_no_fly", use_container_width=True):
                set_option("Without Flight")
                st.rerun()

        # 2. With Flight Card
        with col2:
            active = "selected" if st.session_state['flight_option'] == "With Flight" else ""
            flight_status = f"₹{int(price_with_flight):,}" if data['flight'] else "Not Available"
            st.markdown(f"""
            <div class='price-box {active}'>
                <div style='color:#666; font-size:12px;'>Starting from <b>{sel['src']}</b></div>
                <div style='font-weight:bold; font-size:16px;'>With Flight</div>
                <div class='big-price'>{flight_status}</div>
                <div style='font-size:10px; color:#888;'>per person</div>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Select: With Flight", key="btn_fly", use_container_width=True):
                set_option("With Flight")
                st.rerun()

        st.divider()

        # --- ITINERARY & PAYMENT ---
        c_content, c_sidebar = st.columns([2.5, 1.2])

        with c_content:
            tab1, tab2 = st.tabs(["ITINERARY", "SUMMARY"])
            
            with tab1:
                # Flight Details
                if st.session_state['flight_option'] == "With Flight" and data['flight']:
                    f = data['flight']
                    st.info(f"✈️ **Flight Included:** {f['airline']} | {f['duration_str']}")
                
                # Hotel Details
                if data['hotel']:
                    h = data['hotel']
                    st.success(f"🏨 **Stay Included:** {h['name']} ({'⭐' * int(h.get('rating', 3))})")

                # Day-wise Plan
                for day in plan.get('itinerary', []):
                    with st.expander(f"Day {day['day']}: {day.get('title', 'Activity')}", expanded=True):
                        st.markdown(f"<span class='day-circle'>Day {day['day']}</span> {day.get('details', 'Relax and enjoy.')}", unsafe_allow_html=True)
                        st.caption(f"💤 {day.get('stay', 'Hotel Stay')}")

            with tab2:
                st.write(f"**Inclusions:** {', '.join(plan.get('inclusions', []))}")
                st.write(f"**Highlights:** {', '.join(plan.get('highlights', []))}")

        # --- SIDEBAR (Payment) ---
        with c_sidebar:
            with st.container(border=True):
                # Calculate Total
                final_pp = price_with_flight if st.session_state['flight_option'] == "With Flight" else price_no_flight
                grand_total = final_pp * sel['pax']
                
                st.markdown(f"<div style='font-size:12px; color:red; text-decoration:line-through;'>₹{int(grand_total * 1.15):,}</div>", unsafe_allow_html=True)
                st.markdown(f"<div style='font-size:28px; font-weight:bold; color:#0084FF;'>₹{int(grand_total):,}</div>", unsafe_allow_html=True)
                st.caption(f"Total for {sel['pax']} Travelers")
                
                st.divider()
                st.write(f"**Selected:** {st.session_state['flight_option']}")
                
                if st.button("PROCEED TO PAYMENT", type="primary", use_container_width=True):
                    # Save Booking
                    booking_info = {
                        "trip_name": plan.get('trip_title'),
                        "type": st.session_state['flight_option'],
                        "flight": data['flight']['airline'] if st.session_state['flight_option'] == "With Flight" and data['flight'] else "None",
                        "hotel": data['hotel']['name'],
                        "date": str(sel['date'])
                    }
                    
                    conn = database.get_connection()
                    if conn:
                        cursor = conn.cursor()
                        # Check Wallet
                        user_id = st.session_state.get('user', {}).get('id', 0)
                        cursor.execute("SELECT wallet_balance FROM users WHERE id = %s", (user_id,))
                        res = cursor.fetchone()
                        balance = res[0] if res else 0
                        
                        if balance >= grand_total:
                            cursor.execute("UPDATE users SET wallet_balance = wallet_balance - %s WHERE id = %s", (grand_total, user_id))
                            cursor.execute("INSERT INTO bookings (user_id, booking_type, details, total_price, status) VALUES (%s, 'MMT-PACKAGE', %s, %s, 'CONFIRMED')",
                                           (user_id, json.dumps(booking_info), grand_total))
                            conn.commit()
                            st.balloons()
                            st.success("🎉 Trip Booked Successfully!")
                        else:
                            st.error(f"❌ Insufficient Wallet Balance (₹{balance:,}). Needed: ₹{grand_total:,}")
                        conn.close()