import streamlit as st
import transport
import datetime
import time
import re
from fpdf import FPDF
import database

# ==========================================
# 1. PROFESSIONAL PDF GENERATOR
# ==========================================
class PDF(FPDF):
    def header(self):
        self.set_fill_color(23, 43, 77) 
        self.rect(0, 0, 210, 30, 'F')
        self.set_font('Arial', 'B', 20)
        self.set_text_color(255, 255, 255)
        self.set_xy(10, 8)
        self.cell(0, 10, 'SmartTrip Booking', 0, 1, 'L')
        self.set_font('Arial', '', 10)
        self.cell(0, 5, 'E-Ticket / Booking Confirmation', 0, 1, 'L')
        self.ln(15)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, 'Page ' + str(self.page_no()) + ' | Support: help@smarttrip.com', 0, 0, 'C')

def generate_professional_pdf(pnr, data):
    pdf = PDF()
    pdf.add_page()
    pdf.set_text_color(0, 0, 0)
    
    # PNR Block
    pdf.set_fill_color(240, 244, 248)
    pdf.rect(10, 35, 190, 25, 'F')
    pdf.set_xy(15, 40)
    
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(40, 6, "PNR Number", 0, 0)
    pdf.cell(100, 6, "Booking Date", 0, 0)
    pdf.cell(50, 6, "Status", 0, 1)
    
    pdf.set_font("Arial", "", 12)
    pdf.set_text_color(231, 113, 27)
    pdf.cell(40, 8, pnr, 0, 0)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(100, 8, datetime.datetime.now().strftime("%d %b %Y"), 0, 0)
    pdf.set_text_color(39, 174, 96)
    pdf.cell(50, 8, "CONFIRMED", 0, 1)
    
    # Trip Details
    pdf.ln(10)
    pdf.set_text_color(0,0,0)
    pdf.set_font("Arial", 'B', 14)
    pdf.cell(0, 10, f"{data['transport_name']}", 0, 1)
    
    pdf.set_font("Arial", '', 11)
    pdf.cell(0, 6, f"Travel Date: {data['travel_date']}", 0, 1)
    if 'class' in data and data['mode'] == 'TRAIN':
        pdf.cell(0, 6, f"Class: {data['class']}", 0, 1)
    elif 'class' in data:
        pdf.cell(0, 6, f"Bus Type: {data['class']}", 0, 1)
        
    if data.get('seat_numbers'):
        pdf.cell(0, 6, f"Seats: {', '.join(data['seat_numbers'])}", 0, 1)

    # Passenger Table
    pdf.ln(10)
    pdf.set_font("Arial", 'B', 12)
    pdf.set_fill_color(23, 43, 77)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(80, 10, "Passenger Name", 1, 0, 'L', True)
    pdf.cell(30, 10, "Age", 1, 0, 'C', True)
    pdf.cell(30, 10, "Gender", 1, 0, 'C', True)
    pdf.cell(50, 10, "Seat / Status", 1, 1, 'C', True)
    
    pdf.set_font("Arial", '', 11)
    pdf.set_text_color(0, 0, 0)
    
    for p in data['passengers']:
        pdf.cell(80, 10, p['name'], 1)
        pdf.cell(30, 10, str(p['age']), 1, 0, 'C')
        pdf.cell(30, 10, p['gender'], 1, 0, 'C')
        pdf.cell(50, 10, "CNF", 1, 1, 'C')

    # Payment Info
    pdf.ln(10)
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(140, 10, "Payment Mode", 1)
    pdf.cell(50, 10, "Amount Paid", 1, 1, 'R')
    
    pdf.set_font("Arial", '', 11)
    method = data['payment']['method']
    if data['payment']['wallet_used'] > 0:
        method += f" + Wallet (INR {data['payment']['wallet_used']})"
        
    pdf.cell(140, 10, method, 1)
    pdf.cell(50, 10, f"INR {data['payment']['final_amount']}", 1, 1, 'R')
    
    return pdf.output(dest='S').encode('latin-1')

# ==========================================
# 2. HELPER: VISUAL SEAT MAP
# ==========================================
def render_bus_seat_map(bus_id, bus_type, travel_date):
    st.markdown("### 💺 Select Your Seats")
    booked_seats = transport.get_booked_seats(bus_id, travel_date, "BUS")
    
    def render_grid(prefix, rows, cols, gap_col=None):
        for r in range(1, rows + 1):
            c_cols = st.columns(cols + (1 if gap_col else 0))
            col_iter = 0
            for c in range(1, cols + 1):
                if gap_col and c == gap_col + 1:
                    with c_cols[col_iter]: st.write("") 
                    col_iter += 1
                
                seat_id = f"{prefix}{r}{chr(64+c)}"
                is_booked = seat_id in booked_seats
                is_sel = seat_id in st.session_state.selected_seats
                
                with c_cols[col_iter]:
                    if is_booked:
                        st.button(f"✖ {seat_id}", key=seat_id, disabled=True)
                    else:
                        label = f"✔ {seat_id}" if is_sel else f"⬜ {seat_id}"
                        ctype = "primary" if is_sel else "secondary"
                        if st.button(label, key=seat_id, type=ctype):
                            if is_sel: st.session_state.selected_seats.remove(seat_id)
                            else: st.session_state.selected_seats.append(seat_id)
                            st.rerun()
                col_iter += 1

    if "Sleeper" in bus_type:
        t1, t2 = st.tabs(["Lower Deck", "Upper Deck"])
        with t1: render_grid("L", 5, 3)
        with t2: render_grid("U", 5, 3)
    else:
        render_grid("S", 10, 4, gap_col=2)
        
    st.caption(f"Selected: {', '.join(st.session_state.selected_seats)}")

# ==========================================
# 3. HELPER: PAYMENT GATEWAY UI (FIXED)
# ==========================================
def render_payment_gateway(total_amount):
    st.markdown("### 💳 Payment Gateway")
    
    # 1. Wallet Check
    conn = database.get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT wallet_balance FROM users WHERE id=%s", (st.session_state.user['id'],))
    wallet_bal = float(cur.fetchone()['wallet_balance'])
    conn.close()
    
    wallet_deduction = 0
    use_wallet = st.checkbox(f"Use Wallet Balance (Available: ₹{wallet_bal})", value=True)
    
    if use_wallet:
        if wallet_bal >= total_amount:
            wallet_deduction = total_amount
            payable_amount = 0
        else:
            wallet_deduction = wallet_bal
            payable_amount = total_amount - wallet_bal
    else:
        payable_amount = total_amount

    # 2. Payment Breakdown
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Fare", f"₹{total_amount}")
    c2.metric("Wallet", f"- ₹{wallet_deduction}")
    c3.metric("To Pay", f"₹{payable_amount}")
        
    # 3. Selection Logic
    if payable_amount > 0:
        # Explicit Radio Button to choose ONE method
        pay_mode = st.radio("Select Payment Method:", ["UPI", "Credit/Debit Card"], horizontal=True)
        
        if pay_mode == "UPI":
            vpa = st.text_input("Enter UPI ID (e.g. user@okhdfc)")
            if vpa:
                if re.match(r"^[\w.-]+@[\w.-]+$", vpa):
                    st.success("Valid UPI ID ✅")
                    return True, {
                        "final_amount": total_amount,
                        "wallet_used": wallet_deduction,
                        "payable_via_gateway": payable_amount,
                        "method": "UPI"
                    }
                else:
                    st.error("Invalid UPI ID format")
                    return False, {}
            return False, {} 
        elif pay_mode == "Credit/Debit Card":
            c1, c2 = st.columns(2)
            card_num = c1.text_input("Card Number", max_chars=16, placeholder="4111 1111 1111 1111")
            c2.text_input("Name on Card")
            c3, c4 = st.columns(2)
            card_exp = c3.text_input("Expiry (MM/YY)", max_chars=5, placeholder="12/28")
            card_cvv = c4.text_input("CVV", max_chars=3, type="password")
            
            if card_num and card_exp and card_cvv:
                if len(card_num) == 16 and "/" in card_exp and len(card_cvv) == 3:
                    st.success("Card Details Verified ✅")
                    return True, {
                        "final_amount": total_amount,
                        "wallet_used": wallet_deduction,
                        "payable_via_gateway": payable_amount,
                        "method": "Card"
                    }
                else:
                    st.warning("Invalid Card Details")
                    return False, {}
            return False, {} 
            
    else:
        st.success("Full amount covered by Wallet! No extra payment needed.")
        return True, {
            "final_amount": total_amount,
            "wallet_used": wallet_deduction, 
            "payable_via_gateway": 0,
            "method": "Wallet"
        }

    return False, {}

# ==========================================
# 4. MAIN PAGE LOGIC
# ==========================================
def show_page(mode="TRAIN"):
    INDIAN_CITIES = transport.get_unique_cities()
    
    st.title(f"{'🚆 Book Trains' if mode=='TRAIN' else '🚌 Book Bus'}")

    # Initialize State
    if 'search_results' not in st.session_state: st.session_state.search_results = None
    if 'selected_transport' not in st.session_state: st.session_state.selected_transport = None
    if 'booking_success' not in st.session_state: st.session_state.booking_success = False
    if 'selected_seats' not in st.session_state: st.session_state.selected_seats = []
    
    # State for SWAP logic
    if 'sb_src' not in st.session_state: st.session_state.sb_src = "Delhi"
    if 'sb_dst' not in st.session_state: st.session_state.sb_dst = "Mumbai"
    
    def swap_cities():
        st.session_state.sb_src, st.session_state.sb_dst = st.session_state.sb_dst, st.session_state.sb_src

    # --- SEARCH BAR ---
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([3, 0.5, 3, 2])
        
        with c1:
            src = st.selectbox("From", INDIAN_CITIES, key="sb_src")
        
        with c2:
            st.write("")
            st.write("")
            st.button("⇄", on_click=swap_cities, help="Swap Cities")
        
        with c3:
            dst = st.selectbox("To", INDIAN_CITIES, key="sb_dst")
            
        with c4:
            t_date = st.date_input("Travel Date", min_value=datetime.date.today())
        
        if st.button("Search Transport 🔍", type="primary", use_container_width=True):
            with st.spinner("Fetching best routes..."):
                st.session_state.selected_transport = None 
                st.session_state.booking_success = False
                st.session_state.selected_seats = []
                
                if mode == "TRAIN": 
                    st.session_state.search_results = transport.search_trains(src, dst, t_date)
                else: 
                    st.session_state.search_results = transport.search_buses(src, dst, t_date)

    # --- SUCCESS SCREEN ---
    if st.session_state.booking_success:

        st.success(f"✅ Booking Confirmed! PNR: {st.session_state.last_pnr}")
        c1, c2 = st.columns(2)
        with c1:
            st.download_button("Download Ticket (PDF)", st.session_state.last_pdf, f"Ticket_{st.session_state.last_pnr}.pdf", "application/pdf", use_container_width=True)
        with c2:
            if st.button("Make Another Booking", use_container_width=True):
                st.session_state.booking_success = False
                st.session_state.selected_transport = None
                st.rerun()
        return

    # --- RESULTS ---
    res = st.session_state.search_results
    if res is not None:
        if not res:
            st.warning("No transport found for this route/date.")
        elif st.session_state.selected_transport is None:
            st.write(f"Found {len(res)} options")
            for r in res:
                with st.container(border=True):
                    c1, c2, c3 = st.columns([4, 2, 2])
                    with c1:
                        if mode == "TRAIN":
                            st.markdown(f"**{r['name']} ({r['number']})**")
                            st.caption(f"{r['departure_time'].strftime('%H:%M')} ➝ {r['arrival_time'].strftime('%H:%M')} | {r['duration']}")
                        else:
                            op = r.get('operator', r.get('operator_name', 'Bus'))
                            st.markdown(f"**{op}**")
                            st.caption(r.get('type', r.get('bus_type')))
                            st.caption(f"{r['departure_time'].strftime('%H:%M')} ➝ {r['arrival_time'].strftime('%H:%M')}")
                    with c2:
                        if mode == "TRAIN":
                            st.markdown(f"SL: ₹{int(r['prices']['GN'])}")
                            st.markdown(f"3A: ₹{int(r['prices']['3A'])}")
                        else:
                            st.markdown(f"₹{int(r['price'])}")
                            st.markdown(f"★ {r['rating']}")
                    with c3:
                        st.write("")
                        if st.button("Select", key=f"btn_{r['id']}", use_container_width=True):
                            st.session_state.selected_transport = r
                            st.rerun()
        
        # --- BOOKING FLOW ---
        else:
            sel = st.session_state.selected_transport
            st.button("← Back", on_click=lambda: st.session_state.update(selected_transport=None))
            st.divider()
            
            t_name = sel['name'] if mode=="TRAIN" else sel.get('operator', sel.get('operator_name'))
            st.subheader(f"Booking: {t_name}")
            
            # 1. Configuration
            price_per_pax = 0
            cls_name = "Standard"
            
            if mode == "TRAIN":
                cls_opts = [("GN", "General"), ("3A", "3 Tier AC"), ("2A", "2 Tier AC"), ("1A", "1st AC")]
                cls_code = st.radio("Class", [c[0] for c in cls_opts], horizontal=True, format_func=lambda x: f"{x} (₹{int(sel['prices'][x])})")
                price_per_pax = sel['prices'][cls_code]
                cls_name = cls_code
                
                num_pax = st.number_input("Passengers", 1, 6, 1)
                st.session_state.selected_seats = [f"Waitlist {i+1}" for i in range(num_pax)]
            
            else:
                render_bus_seat_map(sel['id'], sel.get('type', sel.get('bus_type')), t_date)
                num_pax = len(st.session_state.selected_seats)
                price_per_pax = sel['price']
                cls_name = sel.get('type', sel.get('bus_type'))
                
                if num_pax == 0:
                    st.warning("Please select seats to proceed.")
                    st.stop()

            # 2. Passenger Details
            st.markdown("#### 👤 Passenger Details")
            passengers = []
            for i in range(num_pax):
                c1, c2, c3 = st.columns([3, 1, 1])
                name = c1.text_input(f"Name {i+1}", key=f"nm_{i}")
                age = c2.number_input(f"Age {i+1}", 1, 100,18, key=f"ag_{i}")
                gen = c3.selectbox(f"Gender {i+1}", ["M", "F"], key=f"gn_{i}")
                passengers.append({"name": name, "age": age, "gender": gen})

            st.divider()
            
            # 3. Payment Gateway (Now Corrected)
            total_cost = num_pax * price_per_pax
            is_valid_payment, pay_meta = render_payment_gateway(total_cost)
            
            # 4. Confirm Button
            if st.button("Confirm Booking & Pay", type="primary", use_container_width=True, disabled=not is_valid_payment):
                if any(not p['name'] for p in passengers):
                    st.error("Please fill all passenger names!")
                else:
                    with st.spinner("Processing Payment..."):
                        time.sleep(2)
                        
                        booking_data = {
                            "id": sel['id'],
                            "mode": mode,
                            "travel_date": t_date.strftime("%Y-%m-%d"),
                            "seat_numbers": st.session_state.selected_seats if mode=="BUS" else [],
                            "class": cls_name,
                            "passengers": passengers,
                            "transport_name": t_name,
                            "payment": pay_meta
                        }
                        
                        ok, msg = transport.book_transport_ticket(st.session_state.user['id'], booking_data)
                        
                        if ok:
                            st.session_state.booking_success = True
                            st.session_state.last_pnr = msg
                            st.session_state.last_pdf = generate_professional_pdf(msg, booking_data)
                            st.rerun()
                        else:
                            st.error(f"Booking Failed: {msg}")