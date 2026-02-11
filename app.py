import streamlit as st
import sys

# 1. Page Config
st.set_page_config(page_title="Smart Trip", layout="wide")

# 2. CSS & Imports
st.markdown("""
<style>
    .stButton>button { width: 100%; border-radius: 5px; font-weight: bold; }
    .sidebar .sidebar-content { background-color: #f5f5f5; }
</style>
""", unsafe_allow_html=True)

try:
    import auth, database, ui_flights, ui_hotels, ui_transport, ui_groups, ui_ai, ui_bookings
    import ui_planner
    import json
except ImportError as e:
    st.error(f"Module missing: {e}")
    st.stop()

# ... inside app.py ...

# 3. Database Init
if 'db_initialized' not in st.session_state:
    try:
        database.init_db()
        st.session_state['db_initialized'] = True
    except Exception as e:
        st.error(f"DB Error: {e}")
        st.stop()

# 4. Auth Check
if 'user' not in st.session_state: st.session_state['user'] = None

def main():
    if st.session_state['user']:
        show_dashboard()
    else:
        show_auth_page()

def show_auth_page():
    st.title("Smart Trip Booking")
    tab1, tab2 = st.tabs(["Login", "Register"])
    with tab1:
        e = st.text_input("Email", key="l_e")
        p = st.text_input("Password", type="password", key="l_p")
        if st.button("Login"):
            u, m = auth.login_user(e, p)
            if u: st.session_state['user'] = u; st.rerun()
            else: st.error(m)
    with tab2:
        re = st.text_input("Email", key="r_e")
        rp = st.text_input("Password", type="password", key="r_p")
        if st.button("Register"):
            ok, m = auth.register_user(re, rp)
            if ok: st.success(m)
            else: st.error(m)

def show_dashboard():
    user = st.session_state['user']
    
    # --- LIVE WALLET UPDATE ---
    conn = database.get_connection()
    if conn:
        c = conn.cursor(dictionary=True)
        c.execute("SELECT wallet_balance FROM users WHERE id=%s", (user['id'],))
        r = c.fetchone()
        if r: st.session_state['user']['wallet_balance'] = float(r['wallet_balance'])
        conn.close()
    
    with st.sidebar:
        st.markdown(f"### 👤 {user['email']}")
        st.markdown(f"""
        <div style="background:#e8f5e9;padding:10px;border-radius:5px;border:1px solid #c8e6c9;text-align:center;">
            <small>Wallet Balance</small><br>
            <b style="font-size:1.2em;color:#2e7d32;">₹{st.session_state['user'].get('wallet_balance', 0.0):,.2f}</b>
        </div>
        """, unsafe_allow_html=True)
        
        st.write("") # Spacer
        
        # --- UPDATED SIDEBAR MENU ---
        menu = st.radio("Navigate", [
            "✈️ Flights", 
            "🏨 Hotels", 
            "🚆 Train",    
            "🚌 Bus",
            "💸 Budget splitter", 
            "📦 Package Planner",
            "📂 My Bookings"
        ])
        
        st.divider()
        if st.button("Logout"):
            st.session_state['user'] = None
            st.rerun()

    if "Flights" in menu: ui_flights.show_page()
    elif "Hotels" in menu: ui_hotels.show_page()
    elif "Bus" in menu: ui_transport.show_page('BUS')
    elif "Train" in menu: ui_transport.show_page('TRAIN')
    elif "Package Planner" in menu: ui_planner.show_page()
    elif "Planner" in menu: ui_ai.show_planner()
    elif "Budget splitter" in menu: ui_groups.show_page()
    elif "My Bookings" in menu: ui_bookings.show_page()

if __name__ == "__main__":
    main()