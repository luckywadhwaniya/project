import streamlit as st
import database
import hotels
import planner
import json
from datetime import datetime as dt, timedelta

# ---------------- CITY MAP ----------------
CITY_MAP = {
    "Ahmedabad": "AMD", "Bangalore": "BLR", "Chennai": "MAA", "Delhi": "DEL",
    "Goa": "GOI", "Hyderabad": "HYD", "Jaipur": "JAI", "Kolkata": "CCU",
    "Mumbai": "BOM", "Pune": "PNQ", "Udaipur": "UDR", "Surat": "STV"
}

# ---------------- HELPER 1: TRANSPORT FETCH ----------------
def fetch_transport_from_db(src, dest, travel_date, mode):
    conn = database.get_connection()
    if not conn: return []

    cursor = conn.cursor(dictionary=True)

    config = {
        "Flight": {"table": "flights", "price": "base_price", "name": "airline", "date_filter": True},
        "Train": {"table": "trains", "price": "price_sl", "name": "train_name", "date_filter": False},
        "Bus": {"table": "buses", "price": "base_price", "name": "operator_name", "date_filter": False}
    }

    table = config[mode]["table"]
    price_col = config[mode]["price"]
    name_col = config[mode]["name"]
    use_date = config[mode]["date_filter"]

    query = f"SELECT * FROM {table} WHERE LOWER(source) LIKE %s AND LOWER(destination) LIKE %s"
    cursor.execute(query, (f"%{src.lower()}%", f"%{dest.lower()}%"))
    results = cursor.fetchall()

    valid_results = []
    selected_date = travel_date.strftime("%Y-%m-%d")

    for r in results:
        if use_date:
            dep_time = r.get("departure_time")
            if not dep_time: continue
            if hasattr(dep_time, "strftime"):
                db_date = dep_time.strftime("%Y-%m-%d")
            else:
                db_date = str(dep_time)[:10]
            if db_date != selected_date: continue

        r["ui_display_name"] = r.get(name_col, "Unknown")
        r["ui_price"] = float(r.get(price_col) or 0)
        valid_results.append(r)

    conn.close()
    return valid_results

# ---------------- HELPER 2: GET PACKAGE TYPES ----------------
def get_package_types(city):
    conn = database.get_connection()
    if not conn: return ["Standard"]
    cursor = conn.cursor(dictionary=True)
    try:
        query = "SELECT DISTINCT package_name FROM package_itineraries WHERE city_name = %s"
        cursor.execute(query, (city,))
        results = cursor.fetchall()
        packages = [r['package_name'] for r in results if r['package_name']]
        return packages if packages else ["Standard"]
    except:
        return ["Standard"]
    finally:
        conn.close()

# ---------------- HELPER 3: ITINERARY FETCH ----------------
def get_database_itinerary(city, days, package_name="Standard"):
    conn = database.get_connection()
    if not conn: return []

    cursor = conn.cursor(dictionary=True)
    try:
        query = """
            SELECT * FROM package_itineraries 
            WHERE city_name = %s AND (package_name = %s OR package_name IS NULL)
            ORDER BY day_number ASC
        """
        cursor.execute(query, (city, package_name))
    except:
        query = "SELECT * FROM package_itineraries WHERE city_name = %s ORDER BY day_number ASC"
        cursor.execute(query, (city,))
        
    activities = cursor.fetchall()
    conn.close()

    final_plan = []
    for day_num in range(1, days + 1):
        day_activity = next((a for a in activities if a['day_number'] == day_num), None)
        if day_activity:
            final_plan.append({
                "day": day_num,
                "title": day_activity['activity_title'],
                "details": day_activity['activity_details'],
                "cost": float(day_activity['estimated_cost'])
            })
        else:
            final_plan.append({
                "day": day_num,
                "title": "Relax & Local Exploration",
                "details": "Free time for shopping, trying local food, or leisure at the hotel.",
                "cost": 500.0
            })
    return final_plan

# ---------------- MAIN UI ----------------
def show_page():
    st.title("📦 Smart Trip Package Planner")

    if "pkg_step" not in st.session_state: st.session_state.pkg_step = 1
    if "pkg_data" not in st.session_state: st.session_state.pkg_data = {}

    # ---------------- STEP 1 ----------------
    if st.session_state.pkg_step == 1:
        with st.form("trip_form"):
            st.subheader("Trip Details")
            col1, col2 = st.columns(2)
            with col1:
                src = st.selectbox("Source City", list(CITY_MAP.keys()))
                dest = st.selectbox("Destination City", list(CITY_MAP.keys()), index=4)
            with col2:
                date = st.date_input("Travel Date", min_value=dt.now())
                days = st.number_input("Days", min_value=1, value=3)
            pax = st.number_input("Travelers", min_value=1, value=1)

            if st.form_submit_button("Start Planning"):
                st.session_state.pkg_data = {"src": src, "dest": dest, "date": date, "days": days, "pax": pax}
                st.session_state.pkg_step = 2
                st.rerun()

    # ---------------- STEP 2 ----------------
    elif st.session_state.pkg_step == 2:
        data = st.session_state.pkg_data
        st.subheader(f"Select Transport: {data['src']} → {data['dest']}")
        mode = st.radio("Transport Mode", ["Flight", "Train", "Bus"], horizontal=True)
        results = fetch_transport_from_db(data["src"], data["dest"], data["date"], mode)

        if not results:
            st.error(f"No {mode} found for selected date.")
        else:
            for item in results:
                with st.container(border=True):
                    c1, c2 = st.columns([3, 1])
                    c1.write(f"**{item['ui_display_name']}**")
                    c1.caption(f"Departure: {item['departure_time']}")
                    price = item["ui_price"]
                    if c2.button(f"Select ₹{price}", key=f"{mode}_{item['id']}"):
                        st.session_state.pkg_data["transport"] = item
                        st.session_state.pkg_data["t_cost"] = price * data["pax"]
                        st.session_state.pkg_step = 3
                        st.rerun()
        if st.button("⬅ Back"):
            st.session_state.pkg_step = 1
            st.rerun()

    # ---------------- STEP 3 ----------------
    elif st.session_state.pkg_step == 3:
        data = st.session_state.pkg_data
        st.subheader(f"Select Hotel in {data['dest']}")
        check_out = data["date"] + timedelta(days=data["days"])

        with st.spinner("Fetching live hotels..."):
            h_list, err = hotels.get_hotels(data["dest"], data["date"].strftime("%Y-%m-%d"), check_out.strftime("%Y-%m-%d"))

        if h_list:
            for h in h_list[:5]:
                with st.container(border=True):
                    c1, c2 = st.columns([3, 1])
                    c1.write(f"**{h['name']}**")
                    c1.write(f"Rating: {h.get('rating','N/A')}⭐")
                    price = float(h.get("price", 0))
                    if c2.button(f"Select ₹{price}", key=f"hotel_{h['name']}"):
                        st.session_state.pkg_data["hotel"] = h
                        st.session_state.pkg_data["h_cost"] = price * data["days"]
                        st.session_state.pkg_step = 4
                        st.rerun()
        else:
            st.warning("No live hotels found.")
            if st.button("Skip Hotel"): 
                st.session_state.pkg_data["hotel"] = {"name": "No Hotel Selected"}
                st.session_state.pkg_data["h_cost"] = 0
                st.session_state.pkg_step = 4
                st.rerun()

    # ---------------- STEP 4----------------
    elif st.session_state.pkg_step == 4:
        data = st.session_state.pkg_data
        st.subheader(f"✅ Trip to {data['dest']} - Choose Your Package")

        pkg_types = get_package_types(data['dest'])
        selected_pkg = st.radio("Select Package Category:", pkg_types, horizontal=True)

        with st.spinner(f"Loading '{selected_pkg}' Plan..."):
            itinerary = get_database_itinerary(data['dest'], data['days'], selected_pkg)

        col1, col2 = st.columns([2, 1])

        with col1:
            st.markdown(f"### 📅 Schedule ({selected_pkg})")
            if not itinerary:
                st.info("No pre-set package found in database.")
            else:
                for item in itinerary:
                    with st.expander(f"Day {item['day']}: {item['title']}", expanded=True):
                        st.write(item['details'])
                        st.caption(f"Activity Cost: ₹{item['cost']}")

        with col2:
            st.markdown("### 💰 Bill Summary")
            t_cost = data.get("t_cost", 0)
            h_cost = data.get("h_cost", 0)
            act_cost = sum(item['cost'] for item in itinerary) * data["pax"]
            total_price = t_cost + h_cost + act_cost

            st.write(f"**Transport:** ₹{t_cost:,.2f}")
            st.write(f"**Hotel:** ₹{h_cost:,.2f}")
            st.write(f"**Activities:** ₹{act_cost:,.2f}")
            st.divider()
            st.metric("Grand Total", f"₹{total_price:,.2f}")

            # --- DB INSERTION LOGIC START ---
            if st.button("Confirm Booking", type="primary"):
                conn = database.get_connection()
                if conn:
                    cursor = conn.cursor()
                    
                    # 1. Structure JSON for ui_bookings.py compatibility
                    booking_details = {
                        "source": data['src'],
                        "destination": data['dest'],
                        "travel_date": str(data['date']),
                        "passengers_count": data['pax'],
                        "pkg_name": selected_pkg,
                        "transport": data.get('transport'),
                        "hotel": data.get('hotel'),
                        "itinerary": itinerary,
                        "costs": {
                            "transport": t_cost,
                            "hotel": h_cost,
                            "activities": act_cost
                        }
                    }
                    details_json = json.dumps(booking_details, default=str)
                    
                    user_id = st.session_state.get('user', {}).get('id', 1)

                    try:
                        cursor.execute("""
                            INSERT INTO bookings 
                            (user_id, booking_type, details, total_price, status, booking_date) 
                            VALUES (%s, 'MMT-PACKAGE', %s, %s, 'CONFIRMED', NOW())
                        """, (user_id, details_json, total_price))
                        conn.commit()
                       
                        st.success(f"🎉 '{selected_pkg}' Package Booked Successfully!")
                    except Exception as e:
                        st.error(f"Booking Failed: {e}")
                    finally:
                        conn.close()
        
        if st.button("⬅ Back to Hotels"):
            st.session_state.pkg_step = 3
            st.rerun()