import streamlit as st
import flights
import database
from datetime import datetime
from fpdf import FPDF

# --- IMPROVED PROFESSIONAL PDF TICKET ---
def generate_pdf_ticket(booking_id, flight_data, passenger_details, payment_info, cabin_class):
    pdf = FPDF()
    pdf.add_page()
    
    # 1. Header
    pdf.set_fill_color(0, 51, 102) # Dark Blue
    pdf.rect(0, 0, 210, 30, 'F')
    pdf.set_font("Arial", 'B', 22)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 20, "E-Ticket Receipt", ln=True, align='C')
    pdf.ln(5)
    
    # 2. Booking Info
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Arial", 'B', 10)
    pdf.cell(100, 6, f"Booking Reference: {booking_id}", ln=0)
    pdf.cell(0, 6, f"Booked On: {datetime.now().strftime('%d %b %Y, %H:%M')}", ln=1, align='R')
    pdf.line(10, 45, 200, 45)
    pdf.ln(10)
    
    # 3. Flight Details (Loop handles Round Trip correctly)
    flights_list = flight_data if isinstance(flight_data, list) else [flight_data]
    leg_labels = ["OUTBOUND FLIGHT", "RETURN FLIGHT"]
    
    for idx, f in enumerate(flights_list):
        label = leg_labels[idx] if len(flights_list) > 1 and idx < 2 else "FLIGHT DETAILS"
        
        # Section Header
        pdf.set_fill_color(240, 240, 240)
        pdf.set_font("Arial", 'B', 12)
        pdf.cell(0, 8, label, ln=True, fill=True)
        pdf.ln(2)
        
        # Airline & Class
        pdf.set_font("Arial", 'B', 14)
        pdf.cell(60, 8, f"{f.get('airline', 'Airline')}", border=0)
        pdf.set_font("Arial", '', 12)
        pdf.cell(0, 8, f"Class: {cabin_class} | Flight: {f.get('flight_number', 'N/A')}", ln=True)
        
        # Route Info
        src_val = f.get('source', 'Origin')
        dst_val = f.get('destination', 'Destination')
        
        try:
            src_clean = src_val.split('(')[0].strip()
            src_code = src_val.split('(')[-1].replace(')', '')
            dst_clean = dst_val.split('(')[0].strip()
            dst_code = dst_val.split('(')[-1].replace(')', '')
        except:
            src_clean, src_code = src_val, ""
            dst_clean, dst_code = dst_val, ""

        y_start = pdf.get_y()
        
        # Time Handling
        d_time = f.get('departure_time')
        a_time = f.get('arrival_time')
        # Ensure datetime objects
        if isinstance(d_time, str): 
            try: d_time = datetime.strptime(d_time, "%Y-%m-%d %H:%M:%S")
            except: d_time = datetime.now()
        if isinstance(a_time, str):
             try: a_time = datetime.strptime(a_time, "%Y-%m-%d %H:%M:%S")
             except: a_time = datetime.now()

        # Departure Column
        pdf.set_font("Arial", 'B', 11)
        pdf.text(12, y_start + 5, src_code)
        pdf.set_font("Arial", '', 10)
        pdf.text(12, y_start + 10, src_clean)
        pdf.set_font("Arial", 'B', 11)
        pdf.text(12, y_start + 16, d_time.strftime('%H:%M'))
        pdf.set_font("Arial", '', 9)
        pdf.text(12, y_start + 21, d_time.strftime('%d %b %Y'))

        # Arrow
        pdf.set_font("Arial", 'B', 14)
        pdf.text(90, y_start + 12, "----->")
        
        # Arrival Column
        pdf.set_font("Arial", 'B', 11)
        pdf.text(140, y_start + 5, dst_code)
        pdf.set_font("Arial", '', 10)
        pdf.text(140, y_start + 10, dst_clean)
        pdf.set_font("Arial", 'B', 11)
        pdf.text(140, y_start + 16, a_time.strftime('%H:%M'))
        pdf.set_font("Arial", '', 9)
        pdf.text(140, y_start + 21, a_time.strftime('%d %b %Y'))

        pdf.ln(25) 
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(5)

    # 4. Passengers
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 8, "PASSENGER DETAILS", ln=True, fill=True)
    pdf.set_font("Arial", 'B', 9)
    pdf.cell(80, 8, "Name", 1)
    pdf.cell(30, 8, "Type", 1)
    pdf.cell(80, 8, "Services", 1)
    pdf.ln()
    
    pdf.set_font("Arial", '', 9)
    for p in passenger_details:
        addons = []
        if p.get('meal'): addons.append("Meal")
        if p.get('baggage'): addons.append("Extra Bag")
        addon_str = ", ".join(addons) if addons else "-"
        pdf.cell(80, 8, str(p['name']), 1)
        pdf.cell(30, 8, str(p['type']).title(), 1)
        pdf.cell(80, 8, addon_str, 1)
        pdf.ln()

    # 5. Payment Summary
    pdf.ln(10)
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 8, "PAYMENT SUMMARY", ln=True, fill=True)
    pdf.set_font("Arial", '', 10)
    
    # Retrieve Values
    cash_paid = float(payment_info.get('cash_paid', 0))
    wallet_used = float(payment_info.get('wallet_used', 0))
    discount = float(payment_info.get('discount', 0))
    
    # Re-calculate Gross (Net + Wallet + Discount)
    gross_total = cash_paid + wallet_used + discount

    def print_row(label, value, bold=False, color=None):
        if bold: pdf.set_font("Arial", 'B', 10)
        else: pdf.set_font("Arial", '', 10)
        
        if color == 'green': pdf.set_text_color(0, 100, 0)
        elif color == 'red': pdf.set_text_color(180, 0, 0)
        else: pdf.set_text_color(0, 0, 0)

        pdf.cell(140, 7, label, border=1)
        pdf.cell(50, 7, f"INR {value:,.2f}", border=1, align='R', ln=True)
        pdf.set_text_color(0, 0, 0)

    print_row("Gross Total (Base Fare + Taxes + Addons)", gross_total, bold=True)
    
    if discount > 0:
        print_row("Coupon Discount", -discount, color='green')
        
    if wallet_used > 0:
        print_row("Paid via Wallet Balance", -wallet_used, color='green')
    
    method_label = f"Net Amount Paid ({payment_info.get('type', 'Mode')})"
    print_row(method_label, cash_paid, bold=True)

    pdf.ln(10)
    pdf.set_font("Arial", 'I', 8)
    pdf.cell(0, 5, "This is a computer-generated receipt. No signature required.", align='C')

    return pdf.output(dest='S').encode('latin-1')

def show_page():
    st.title("✈️ Book Flights")
    
    if 'trip_type' not in st.session_state: st.session_state['trip_type'] = "One Way"
    
    # --- 1. SEARCH SECTION ---
    with st.container(border=True):
        col_type, col_space = st.columns([2, 3])
        with col_type:
            trip_mode = st.radio("Trip Type", ["One Way", "Round Trip"], horizontal=True)
            st.session_state['trip_type'] = trip_mode
        
        cities = flights.get_unique_cities()
        
        c1, c2, c3, c4 = st.columns(4)
        source = c1.selectbox("From", cities, index=cities.index("Delhi - Indira Gandhi International Airport (DEL)") if "Delhi - Indira Gandhi International Airport (DEL)" in cities else 0)
        destination = c2.selectbox("To", cities, index=cities.index("Mumbai - Chhatrapati Shivaji Maharaj Intl Airport (BOM)") if "Mumbai - Chhatrapati Shivaji Maharaj Intl Airport (BOM)" in cities else 1)
        dep_date = c3.date_input("Departure", min_value=datetime.today())
        
        ret_date = None
        if trip_mode == "Round Trip":
            ret_date = c4.date_input("Return", min_value=dep_date)
        
        # --- NEW: Cabin Class & Passengers ---
        c5, c6, c7, c8 = st.columns(4)
        adults = c5.number_input("Adults (12+)", 1, 9, 1)
        children = c6.number_input("Children (2-12)", 0, 9, 0)
        infants = c7.number_input("Infants (0-2)", 0, 9, 0)
        cabin = c8.selectbox("Class", ["Economy", "Business"]) # NEW FEATURE
        
        if st.button("Search Flights 🔍", type="primary", use_container_width=True):
            with st.spinner("Finding best fares..."):
                st.session_state['p_counts'] = {'adults': adults, 'children': children, 'infants': infants}
                st.session_state['cabin_class'] = cabin # Store Class
                
                # Fetch Results
                raw_outbound = flights.search_flights(source, destination, dep_date)
                raw_return = flights.search_flights(destination, source, ret_date) if ret_date else None
                
                # Filter Today's flights by time
                now = datetime.now()
                
                if dep_date == now.date():
                    st.session_state['outbound'] = [f for f in raw_outbound if f['departure_time'] > now]
                else:
                    st.session_state['outbound'] = raw_outbound

                if ret_date and ret_date == now.date():
                    st.session_state['return'] = [f for f in raw_return if f['departure_time'] > now]
                else:
                    st.session_state['return'] = raw_return
                
                st.session_state['sel_out'] = None
                st.session_state['sel_ret'] = None
                st.session_state['search_done'] = True
                if 'last_booking_pdf' in st.session_state: del st.session_state['last_booking_pdf']
            st.rerun()

    # --- 2. RESULTS WITH TOP FILTER BAR ---
    if st.session_state.get('search_done'):
        
        cabin_multiplier = 2.5 if st.session_state.get('cabin_class') == "Business" else 1.0
        
        with st.expander("🛠️ Filter & Sort Options", expanded=True):
            f1, f2 = st.columns([1, 2])
            with f1:
                sort_order = st.selectbox("Sort Results By:", ["Price: Low to High", "Price: High to Low", "Duration: Shortest"])
            
            with f2:
                all_res = st.session_state.get('outbound', []) + (st.session_state.get('return', []) or [])
                if all_res:
                    # Adjust prices for filter logic based on cabin class
                    min_p = int(min(f['price'] * cabin_multiplier for f in all_res))
                    max_p = int(max(f['price'] * cabin_multiplier for f in all_res))
                    if min_p == max_p: max_p += 1000
                    price_range = st.slider("Filter by Price Range (₹)", min_p, max_p, (min_p, max_p))
                else:
                    price_range = (0, 100000)
                    st.warning("No upcoming flights found for today.")

        def render_flight_list(flight_list, key_prefix, selected_id):
            # Apply multiplier for display
            display_list = []
            for f in flight_list:
                f_mod = f.copy()
                f_mod['display_price'] = int(f['price'] * cabin_multiplier)
                display_list.append(f_mod)

            filtered = [f for f in display_list if price_range[0] <= f['display_price'] <= price_range[1]]
            
            if sort_order == "Price: Low to High": filtered.sort(key=lambda x: x['display_price'])
            elif sort_order == "Price: High to Low": filtered.sort(key=lambda x: x['display_price'], reverse=True)
            elif sort_order == "Duration: Shortest": filtered.sort(key=lambda x: x['duration_mins'])
            
            if not filtered:
                st.info("No flights match your filters.")
                return None
            
            for f in filtered:
                is_sel = (selected_id == f['id'])
                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([2, 2, 1.5, 1])
                    c1.markdown(f"**{f['airline']}**")
                    c1.caption(f"{f['flight_number']} | {st.session_state.get('cabin_class', 'Economy')}")
                    c2.write(f"🛫 {f['departure_time'].strftime('%H:%M')} ➝ {f['arrival_time'].strftime('%H:%M')}")
                    
                    # NEW: Refund Badge
                    c2.markdown(":shield: <span style='color:green;font-size:0.8em'>Partially Refundable</span>", unsafe_allow_html=True)
                    
                    c3.markdown(f"#### ₹{f['display_price']:,}")
                    
                    btn_text = "Select" if not is_sel else "Selected"
                    btn_type = "primary" if is_sel else "secondary"
                    
                    if c4.button(btn_text, key=f"{key_prefix}_{f['id']}", type=btn_type):
                        # Store the adjusted price in the selected object
                        f['price'] = f['display_price'] 
                        return f
            return None

        st.subheader("🛫 Outbound Flights")
        sel_out = st.session_state.get('sel_out')
        choice_out = render_flight_list(st.session_state.get('outbound', []), "out", sel_out['id'] if sel_out else None)
        if choice_out: 
            st.session_state['sel_out'] = choice_out
            st.rerun()

        if st.session_state.get('return'):
            st.divider()
            st.subheader("🛬 Return Flights")
            sel_ret = st.session_state.get('sel_ret')
            choice_ret = render_flight_list(st.session_state.get('return', []), "ret", sel_ret['id'] if sel_ret else None)
            if choice_ret:
                st.session_state['sel_ret'] = choice_ret
                st.rerun()

    # --- 3. DYNAMIC BOOKING SECTION ---
    can_book = False
    final_flights = []
    if st.session_state['trip_type'] == "One Way" and st.session_state.get('sel_out'):
        can_book = True; final_flights = [st.session_state['sel_out']]
    elif st.session_state['trip_type'] == "Round Trip" and st.session_state.get('sel_out') and st.session_state.get('sel_ret'):
        can_book = True; final_flights = [st.session_state['sel_out'], st.session_state['sel_ret']]

    if can_book:
        st.divider()
        st.header("📝 Passenger & Payment Details")
        
        p_counts = st.session_state.get('p_counts', {'adults':1, 'children':0, 'infants':0})
        p_list = []
        
        # --- NEW: Contact Details ---
        with st.container(border=True):
            st.subheader("Contact Information")
            c_email, c_mob = st.columns(2)
            contact_email = c_email.text_input("Email Address")
            contact_mobile = c_mob.text_input("Mobile Number")

        # --- PASSENGER FORM ---
        with st.container(border=True):
            st.subheader("Traveler Info")
            total_addons = 0
            
            # Adults
            for i in range(p_counts['adults']):
                with st.expander(f"Adult {i+1}", expanded=True):
                    c1, c2, c3 = st.columns([3, 1, 2])
                    nm = c1.text_input(f"Name", key=f"a_nm_{i}", placeholder="As per Govt ID")
                    ag = c2.number_input("Age", 12, 100, 25, key=f"a_ag_{i}")
                    gen = c3.selectbox("Gender", ["Male", "Female"], key=f"a_gn_{i}")
                    c4, c5 = st.columns(2)
                    meal = c4.checkbox("Add Meal (₹500)", key=f"a_ml_{i}")
                    bag = c5.checkbox("Extra Baggage (₹1000)", key=f"a_bg_{i}")
                    if meal: total_addons += 500
                    if bag: total_addons += 1000
                    p_list.append({'name': nm, 'age': ag, 'gender': gen, 'type': 'adult', 'meal': meal, 'baggage': bag})
            # Children
            for i in range(p_counts['children']):
                with st.expander(f"Child {i+1}"):
                    c1, c2, c3 = st.columns([3, 1, 2])
                    nm = c1.text_input(f"Name", key=f"c_nm_{i}")
                    ag = c2.number_input("Age", 2, 12, 5, key=f"c_ag_{i}")
                    p_list.append({'name': nm, 'age': ag, 'gender': 'Child', 'type': 'child'})

            # Infants
            for i in range(p_counts['infants']):
                with st.expander(f"Infant {i+1}"):
                    nm = st.text_input(f"Name", key=f"i_nm_{i}")
                    p_list.append({'name': nm, 'age': 1, 'gender': 'Infant', 'type': 'infant'})

        # --- CALCULATE FARE COMPONENTS ---
        # 1. Base Prices
        raw_base_fare_total = sum(f['price'] for f in final_flights)
        
        # Passenger Multipliers
        adult_fare = raw_base_fare_total * p_counts['adults']
        child_fare = (raw_base_fare_total * 0.75) * p_counts['children']
        infant_fare = (raw_base_fare_total * 0.10) * p_counts['infants']
        
        base_total = adult_fare + child_fare + infant_fare
        
        # Taxes & Surcharges (Approx 12%)
        taxes = base_total * 0.12
        
        # Coupon Data
        available_coupons = {
            "NONE": 0,
            "WELCOME500 (Flat ₹500 off)": 500,
            "FLYHAPPY (Flat ₹200 off)": 200,
            "SUMMER10 (10% off)": 0.10 
        }

        # --- LAYOUT COLUMNS ---
        st.divider()
        c_pay, c_breakdown = st.columns([1.5, 1])
        
        # --- BREAKDOWN LOGIC ---
        with c_breakdown:
            st.subheader("Fare Breakdown")
            with st.container(border=True):
                coupon_sel = st.selectbox("Apply Coupon", list(available_coupons.keys()))
                
                discount_val = 0
                if "WELCOME500" in coupon_sel: discount_val = 500
                elif "FLYHAPPY" in coupon_sel: discount_val = 200
                elif "SUMMER10" in coupon_sel: discount_val = base_total * 0.10
                
                # Gross Total
                gross_total = (base_total + total_addons + taxes) - discount_val
                if gross_total < 0: gross_total = 0

        # --- PAYMENT LOGIC ---
        with c_pay:
            st.subheader("Select Payment Method")
            
            # Get Wallet Balance
            conn = database.get_connection()
            wallet_bal = 0.0
            if conn:
                c = conn.cursor(dictionary=True)
                c.execute("SELECT wallet_balance FROM users WHERE id=%s", (st.session_state['user']['id'],))
                r = c.fetchone()
                if r: wallet_bal = float(r['wallet_balance'])
                conn.close()

            use_wallet = st.checkbox(f"Use Wallet (Available: ₹{wallet_bal:,.2f})")
            
            deduction = 0.0
            payable_cash = gross_total
            
            if use_wallet:
                deduction = min(wallet_bal, gross_total)
                payable_cash = gross_total - deduction
                if deduction > 0:
                    st.info(f"✅ Wallet Applied: -₹{deduction:,.2f}")
                else:
                    st.warning("Insufficient Wallet Balance.")

            # Payment Prompt
            if payable_cash > 0:
                if use_wallet:
                    st.warning(f"⚠️ Remaining Amount to Pay: ₹{payable_cash:,.2f}")
                else:
                    st.info(f"💳 Total Payable Amount: ₹{payable_cash:,.2f}")
                    
                pay_method = st.radio("Method", ["UPI", "Card"], horizontal=True)
                pay_detail = st.text_input("UPI ID") if pay_method == "UPI" else st.text_input("Card No")
                if pay_method == "Card":
                    cc1, cc2 = st.columns(2)
                    cc1.text_input("Exp")
                    cc2.text_input("CVV", type="password")
            else:
                st.success("🎉 Fully covered by Wallet!")
                pay_method = "Wallet"
                pay_detail = "Full Wallet"  

        # --- RE-RENDER BREAKDOWN DETAILS ---
        with c_breakdown:   
            st.write(f"Base Fare: ₹{base_total:,.2f}")
            if total_addons > 0: st.write(f"Add-ons: ₹{total_addons:,.2f}")
            st.write(f"Taxes & Surcharges (12%): ₹{taxes:,.2f}")
            
            if discount_val > 0:
                st.markdown(f"**Coupon Discount:** -₹{discount_val:,.2f}")
            
            if deduction > 0:
                st.markdown(f"**Wallet Adjustment:** -₹{deduction:,.2f}")

            st.divider()
            st.markdown(f"### Total: ₹{payable_cash:,.2f}")

        # --- BOOK BUTTON ---
        with c_pay:
            if st.button("CONFIRM BOOKING ✈️", type="primary", use_container_width=True):
                valid = True
                if not all(p['name'] for p in p_list): valid = False
                if payable_cash > 0 and not pay_detail: valid = False
                if not contact_email or not contact_mobile: valid = False # Validate Contact
                
                if not valid:
                    st.error("Please fill all details (Contact, Passengers, Payment).")
                else:
                    pay_json = {
                     'type': pay_method, 
                     'detail': pay_detail,
                     'wallet_used': deduction, 
                     'cash_paid': payable_cash,
                     'discount': discount_val, 
                      'taxes': taxes,
                      'contact': {'email': contact_email, 'mobile': contact_mobile},
                      'cabin_class': st.session_state.get('cabin_class', 'Economy')
                    }
                    
                    ids = []
                    err = False
                    with st.spinner("Processing Booking..."):
                        for f in final_flights:
                            # Prorate cost logic
                            ratio = f['price'] / raw_base_fare_total if raw_base_fare_total > 0 else 0
                            leg_cost = payable_cash * ratio 
                            
                            f_save = f.copy()
                            # Fallback if 'source' key is missing or is just a code
                            if 'source' not in f_save: f_save['source'] = source
                            if 'destination' not in f_save: f_save['destination'] = destination

                            ok, res = flights.book_flight(
                                st.session_state['user']['id'],
                                [f_save], 
                                p_counts,
                                p_list,
                                leg_cost,
                                pay_json,
                                use_wallet
                            )
                            if ok: ids.append(str(res))
                            else: err = True; st.error(res); break
                    
                    if not err:
                        st.session_state['last_booking_success'] = True
                        st.session_state['last_booking_pdf'] = generate_pdf_ticket(
                            "-".join(ids), final_flights, p_list, pay_json, st.session_state.get('cabin_class', 'Economy')
                        )
                        st.rerun()

    if st.session_state.get('last_booking_success'):
        with st.container(border=True):
            st.success("✅ Booking Confirmed Successfully!")
            c1, c2 = st.columns(2)
            with c1:
                st.download_button("Download E-Ticket", st.session_state['last_booking_pdf'], "Ticket.pdf", "application/pdf")
            with c2:
                if st.button("Book Another Flight"):
                    del st.session_state['last_booking_success']
                    del st.session_state['last_booking_pdf']
                    st.session_state['search_done'] = False
                    st.session_state['sel_out'] = None
                    st.session_state['sel_ret'] = None
                    st.rerun()