import streamlit as st
import hotels
import math
import database
from datetime import datetime, timedelta
from fpdf import FPDF
import random 
import pandas as pd
import pydeck as pdk

# --- 1. HELPER: ICONS & BADGES ---
def get_amenity_icon(amenity_name):
    amenity_name = amenity_name.lower()
    if "wifi" in amenity_name: return "📶"
    if "pool" in amenity_name: return "🏊"
    if "spa" in amenity_name: return "💆"
    if "parking" in amenity_name: return "🅿️"
    if "gym" in amenity_name or "fitness" in amenity_name: return "🏋️"
    if "restaurant" in amenity_name or "breakfast" in amenity_name: return "🍽️"
    if "ac" in amenity_name or "conditioning" in amenity_name: return "❄️"
    return "✨"

def get_star_display(rating):
    return "⭐" * int(rating)

def get_review_badge(rating):
    if rating >= 4.5: return "🟢 Excellent"
    if rating >= 4.0: return "🟢 Very Good"
    if rating >= 3.5: return "🟡 Good"
    return "🟠 Average"

# --- 2. HELPER: PDF GENERATOR ---
def generate_hotel_voucher(booking_id, hotel, guest, meta, payment_info):
    pdf = FPDF()
    pdf.add_page()
    
    # Header
    pdf.set_fill_color(0, 51, 102) 
    pdf.rect(0, 0, 210, 30, 'F')
    pdf.set_font("Arial", 'B', 20)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 15, "Hotel Booking Voucher", ln=True, align='C')
    pdf.ln(10)
    
    # Status
    pdf.set_text_color(0, 128, 0)
    pdf.set_font("Arial", 'B', 14)
    pdf.cell(0, 10, f"CONFIRMED - Booking ID: {booking_id}", ln=True, align='C')
    pdf.ln(5)
    
    # Hotel Info
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Arial", 'B', 14)
    pdf.cell(0, 10, hotel['name'], ln=True)
    pdf.set_font("Arial", '', 11)
    pdf.cell(0, 6, f"Room Category: {meta.get('room_type', 'Standard')}", ln=True)
    pdf.ln(5)

    # Dates Table
    pdf.set_fill_color(240, 240, 240)
    pdf.set_font("Arial", 'B', 11)
    pdf.cell(50, 8, "Check-in", 1, 0, 'L', True)
    pdf.cell(50, 8, "Check-out", 1, 1, 'L', True)
    pdf.set_font("Arial", '', 11)
    pdf.cell(50, 8, str(meta['check_in']), 1, 0, 'L')
    pdf.cell(50, 8, str(meta['check_out']), 1, 1, 'L')
    pdf.ln(0)
    
    # Guest Info Table
    pdf.set_font("Arial", 'B', 11)
    pdf.cell(50, 8, "Guests", 1, 0, 'L', True)
    pdf.cell(50, 8, "Rooms", 1, 1, 'L', True)
    pdf.set_font("Arial", '', 11)
    pdf.cell(50, 8, f"{meta['adults']}", 1, 0, 'L')
    pdf.cell(50, 8, f"{meta['rooms']}", 1, 1, 'L')
    pdf.ln(10)

    # Primary Guest
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 8, "Primary Guest", ln=True)
    pdf.set_font("Arial", '', 11)
    pdf.cell(0, 6, f"{guest['name']} ({guest['mobile']})", ln=True)
    pdf.cell(0, 6, f"{guest['email']}", ln=True)
    if meta.get('special_request'):
        pdf.ln(2)
        pdf.set_font("Arial", 'I', 10)
        pdf.multi_cell(0, 6, f"Special Request: {meta['special_request']}")
    
    # Payment Summary
    pdf.ln(5)
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(0, 8, "PAYMENT SUMMARY", ln=True, fill=True)
    pdf.set_font("Arial", '', 10)
    
    cash = float(payment_info.get('cash_paid', 0))
    wallet = float(payment_info.get('wallet_used', 0))
    discount = float(payment_info.get('discount', 0))
    gross = cash + wallet + discount

    pdf.cell(140, 7, "Gross Total", 1)
    pdf.cell(50, 7, f"INR {gross:,.2f}", 1, align='R', ln=True)
    
    if discount > 0:
        pdf.set_text_color(0, 100, 0)
        pdf.cell(140, 7, "Discount Applied", 1)
        pdf.cell(50, 7, f"- INR {discount:,.2f}", 1, align='R', ln=True)
    
    if wallet > 0:
        pdf.set_text_color(0, 100, 0)
        pdf.cell(140, 7, "Wallet Adjustment", 1)
        pdf.cell(50, 7, f"- INR {wallet:,.2f}", 1, align='R', ln=True)
    
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Arial", 'B', 11)
    pdf.cell(140, 7, "Net Amount Paid", 1)
    pdf.cell(50, 7, f"INR {cash:,.2f}", 1, align='R', ln=True)
    
    return pdf.output(dest='S').encode('latin-1')

def show_page():
    # --- CSS: PROFESSIONAL UI STYLING ---
    st.markdown("""
        <style>
        .hotel-card { border: 1px solid #e0e0e0; border-radius: 10px; padding: 15px; margin-bottom: 15px; background: white; transition: box-shadow 0.3s; }
        .hotel-card:hover { box-shadow: 0 5px 15px rgba(0,0,0,0.1); border-color: #2196F3; }
        .room-card { border: 1px solid #ddd; border-radius: 8px; padding: 15px; margin-bottom: 10px; background: #fcfcfc; }
        .room-card:hover { border-color: #4CAF50; background: #f1f8e9; }
        .badge { padding: 4px 8px; border-radius: 4px; font-size: 0.85em; font-weight: bold; display: inline-block; margin-right: 5px; }
        .badge-green { background-color: #e8f5e9; color: #2e7d32; }
        .trust-tag { color: #008f00; font-size: 0.8em; font-weight: 500; }
        .big-price { font-size: 1.6em; font-weight: bold; color: #d32f2f; }
        .feature-icon { font-size: 1.1em; margin-right: 5px; }
        </style>
    """, unsafe_allow_html=True)

    if 'h_view_mode' not in st.session_state: st.session_state['h_view_mode'] = 'search'

    # =========================================================
    # VIEW 1: SEARCH & LIST (Professional Listing Page)
    # =========================================================
    if st.session_state['h_view_mode'] == 'search':
        st.title("🏨 Book Hotels")
        
        # --- 1. SEARCH BAR CONTAINER ---
        with st.container(border=True):
            c1, c2, c3 = st.columns([2, 1, 1])
            # Using Text Input for Global Search
            city_input = c1.text_input("Destination", placeholder="e.g. Goa, Mumbai, Dubai")
            check_in = c2.date_input("Check-in", min_value=datetime.today())
            check_out = c3.date_input("Check-out", min_value=check_in + timedelta(days=1))
            
            c4, c5, c6 = st.columns([1,1,2])
            adults = c4.number_input("Adults", 1, 10, 2)
            children = c5.number_input("Children", 0, 5, 0)
            req_rooms = math.ceil(adults / 2)
            c6.info(f"🛏️ Rooms Required: **{req_rooms}**")

            if st.button("SEARCH HOTELS 🔍", type="primary", use_container_width=True):
                with st.spinner(f"Fetching live prices for {city_input}..."):
                    res, err = hotels.get_hotels(city_input, check_in.strftime("%Y-%m-%d"), check_out.strftime("%Y-%m-%d"), adults)
                    if err:
                        st.error(err)
                        st.session_state['h_results'] = None
                    else:
                        st.session_state['h_results'] = res
                        st.session_state['h_meta'] = {
                            "city": city_input, "check_in": check_in, "check_out": check_out,
                            "adults": adults, "rooms": req_rooms
                        }
                        st.session_state['h_results_ready'] = True

        # --- 2. RESULTS & FILTERS ---
        if st.session_state.get('h_results_ready') and st.session_state.get('h_results'):
            results = st.session_state['h_results']
            
            # --- SIDEBAR FILTERS ---
            with st.sidebar:
                st.header("Filters")
                max_price = st.slider("Max Budget (₹)", 1000, 50000, 50000, 1000)
                
                st.write("**Star Category**")
                stars_sel = st.multiselect("Select Class", ["3 Star", "4 Star", "5 Star"], default=["4 Star", "5 Star"])
                
                st.write("**Amenities**")
                amen_sel = st.multiselect("Must have", ["Pool", "WiFi", "Breakfast", "Spa"])
                
              
                
                sort_opt = st.selectbox("Sort By", ["Recommended", "Price: Low to High", "Price: High to Low", "Rating: High to Low"])

            # --- FILTERING LOGIC ---
            filtered = []
            for h in results:
                # 1. Price
                if h['price'] > max_price: continue
                
                # 2. Stars (Simulated if missing)
                h_stars = int(h['rating']) if h['rating'] else 3
                star_str = f"{h_stars} Star"
                # If rating >= 4.5 -> 5 Star, >=4.0 -> 4 Star, else 3 Star approx mapping
                if h['rating'] >= 4.5: mapped_star = "5 Star"
                elif h['rating'] >= 4.0: mapped_star = "4 Star"
                else: mapped_star = "3 Star"
                
                if stars_sel and mapped_star not in stars_sel: continue
                
                # 3. Amenities (Loose match)
                if amen_sel:
                    h_amen_str = " ".join(h.get('amenities', [])).lower()
                    if not any(a.lower() in h_amen_str for a in amen_sel): continue
                
                filtered.append(h)

            # --- SORTING LOGIC ---
            if "Price: Low" in sort_opt: filtered.sort(key=lambda x: x['price'])
            elif "Price: High" in sort_opt: filtered.sort(key=lambda x: x['price'], reverse=True)
            elif "Rating" in sort_opt: filtered.sort(key=lambda x: x['rating'], reverse=True)

            st.subheader(f"Found {len(filtered)} properties in {st.session_state['h_meta']['city']}")
            
            # --- MAP VIEW TOGGLE (FIXED HOVER) ---
            if st.toggle("Show Map View 🗺️"):
                map_data = [{"lat": h['lat'], "lon": h['lon'], "name": h['name']} for h in filtered if h.get('lat')]
                
                if map_data:
                    # FIX: Added pickable=True to enable tooltips
                    layer = pdk.Layer(
                        "ScatterplotLayer", 
                        pd.DataFrame(map_data), 
                        get_position=["lon", "lat"], 
                        get_color=[200, 30, 0, 160], 
                        get_radius=200,
                        pickable=True
                    )
                    
                    st.pydeck_chart(pdk.Deck(
                        map_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
                        initial_view_state=pdk.ViewState(latitude=map_data[0]['lat'], longitude=map_data[0]['lon'], zoom=11),
                        layers=[layer],
                        tooltip={"html": "<b>{name}</b>"}
                    ))
                else:
                    st.warning("⚠️ No location data available for these results.")

            # --- HOTEL LIST CARDS ---
            for h in filtered:
                with st.container():
                    # Custom Layout for Card
                    c1, c2, c3 = st.columns([1.5, 3, 1.2])
                    
                    with c1:
                        st.image(h['image'], use_container_width=True)
                    
                    with c2:
                        st.markdown(f"### {h['name']}")
                        # Visual Ratings
                        stars_icon = get_star_display(h['rating'])
                        rev_badge = get_review_badge(h['rating'])
                        st.markdown(f"{stars_icon} • <span class='badge badge-green'>{rev_badge}</span> ({h['reviews']} reviews)", unsafe_allow_html=True)
                        
                        st.caption("📍 City Center • 2.5km from airport")
                        
                        # Amenities Icons
                        if h['amenities']:
                            icon_str = " ".join([f"{get_amenity_icon(a)} {a}" for a in h['amenities'][:4]])
                            st.markdown(f"<small style='color:#555'>{icon_str}</small>", unsafe_allow_html=True)
                        
                        # Trust Badges
                        trust_html = """<div style='margin-top:5px'><span class='trust-tag'>✅ Free Cancellation</span> &nbsp; <span class='trust-tag'>⚡ Instant Confirmation</span></div>"""
                        st.markdown(trust_html, unsafe_allow_html=True)

                    with c3:
                        st.markdown(f"<div class='big-price'>₹{h['price']:,}</div>", unsafe_allow_html=True)
                        st.caption("per night")
                        st.write("")
                        # ACTION BUTTON -> Switches to Detail View
                        if st.button("View Deal ❯", key=f"btn_{h['name']}", type="primary", use_container_width=True):
                            st.session_state['sel_hotel'] = h
                            st.session_state['h_view_mode'] = 'detail'
                            st.rerun()
                    st.divider()

    # =========================================================
    # VIEW 2: HOTEL DETAIL PAGE (Professional Booking Engine)
    # =========================================================
    elif st.session_state['h_view_mode'] == 'detail':
        h = st.session_state['sel_hotel']
        meta = st.session_state['h_meta']
        
        # Navigation
        if st.button("⬅️ Back to Search Results"):
            st.session_state['h_view_mode'] = 'search'
            st.rerun()

        st.title(h['name'])
        st.write(f"📍 {meta['city']} | ⭐ {h['rating']} Excellent Rating")
        
        # 1. IMAGE GALLERY (Grid Layout)
        col1, col2, col3 = st.columns(3)
        # Mocking extra images since API typically returns main image
        extras = [
            "https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=400&q=80",
            "https://images.unsplash.com/photo-1582719508461-905c673771fd?auto=format&fit=crop&w=400&q=80"
        ]
        with col1: st.image(h['image'], caption="Exterior", use_container_width=True)
        with col2: st.image(extras[0], caption="Luxury Room", use_container_width=True)
        with col3: st.image(extras[1], caption="Poolside & Spa", use_container_width=True)

        # 2. TABS: INFO, REVIEWS, POLICIES
        tab1, tab2, tab3 = st.tabs(["Overview", "Guest Reviews", "Policies"])
        
        with tab1:
            st.write("### About this property")
            st.write("Experience world-class service at this luxury property. Features include a rooftop pool, full-service spa, and 24-hour fitness center. Located in the heart of the city, offering easy access to major attractions.")
            st.write("**Top Amenities:**")
            st.write(" ".join([f"✅ {a}" for a in h.get('amenities', ['WiFi', 'Pool', 'AC', 'Spa'])]))

        with tab2:
            st.write("### What guests are saying")
            # Mock Reviews
            reviews = [
                {"user": "Rahul S.", "rating": 5, "text": "Absolutely stunning views and great service!"},
                {"user": "Priya M.", "rating": 4, "text": "Good stay, breakfast was amazing."},
                {"user": "John D.", "rating": 5, "text": "Clean rooms and very polite staff."}
            ]
            for r in reviews:
                st.markdown(f"**{r['user']}** ({'⭐'*r['rating']})")
                st.caption(r['text'])
                st.divider()

        with tab3:
            st.warning("⚠️ **Cancellation Policy:** Free cancellation until 24 hours before check-in.")
            st.info("🕒 **Check-in:** 2:00 PM | **Check-out:** 11:00 AM")

        st.divider()
        
        # 3. ROOM SELECTION CARDS
        st.subheader("🛏️ Select Your Room")
        
        # Define Room Types with Multipliers
        room_types = [
            {"name": "Standard King", "mult": 1.0, "feat": ["King Bed", "City View", "Free WiFi"]},
            {"name": "Deluxe Ocean View", "mult": 1.3, "feat": ["Ocean View", "Balcony", "Free Breakfast"]},
            {"name": "Executive Suite", "mult": 2.0, "feat": ["Bathtub", "Lounge Access", "Personal Butler"]}
        ]
        
        # Using a Radio button designed as Cards
        selected_room_name = st.radio("Choose Room Category", [r['name'] for r in room_types], label_visibility="collapsed")
        
        # Find selected room data
        room_dat = next(r for r in room_types if r['name'] == selected_room_name)
        nights = (meta['check_out'] - meta['check_in']).days
        base_night_price = int(h['price'] * room_dat['mult'])
        total_stay_cost = base_night_price * meta['rooms'] * nights
        
        # Display Details of Selected Room
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            with c1:
                st.markdown(f"### {selected_room_name}")
                st.write(" • ".join(room_dat['feat']))
                st.success("✅ Includes Free Cancellation & No Pre-payment needed")
            with c2:
                st.markdown(f"<div class='big-price'>₹{base_night_price:,}</div>", unsafe_allow_html=True)
                st.caption("/ night")

        # 4. FINAL BOOKING FORM
        st.divider()
        st.subheader("📝 Guest & Payment Details")
        
        c_form, c_summ = st.columns([1.5, 1])
        
        with c_form:
            g_name = st.text_input("Primary Guest Name")
            c1, c2 = st.columns(2)
            g_mob = c1.text_input("Mobile Number")
            g_mail = c2.text_input("Email Address")
            req = st.text_area("Special Requests (Optional)", placeholder="e.g. Early check-in, High floor, Dietary needs...")
            
        with c_summ:
            with st.container(border=True):
                st.subheader("Fare Breakdown")
                st.write(f"**{nights} Nights** x **{meta['rooms']} Rooms**")
                st.write(f"Room: {selected_room_name}")
                
                # Calculations
                tax = total_stay_cost * 0.12
                
                # Coupon Logic
                coupons = {"NONE":0, "WELCOME500 (Flat ₹500)":500, "SUMMER10 (10% Off)":0.10}
                cpn = st.selectbox("Apply Coupon", list(coupons.keys()))
                
                disc = 0
                if "WELCOME500" in cpn: disc = 500
                elif "SUMMER10" in cpn: disc = total_stay_cost * 0.10
                
                gross = (total_stay_cost + tax) - disc
                if gross < 0: gross = 0
                
                st.write(f"Base Fare: ₹{total_stay_cost:,.2f}")
                st.write(f"Taxes (12%): ₹{tax:,.2f}")
                if disc: st.markdown(f"**Discount:** -₹{disc:,.2f}")
                
                st.divider()
                st.markdown(f"### Total: ₹{gross:,.2f}")
                
                # Wallet Logic
                conn = database.get_connection()
                bal = 0.0
                if conn:
                    cur = conn.cursor()
                    cur.execute("SELECT wallet_balance FROM users WHERE id=%s", (st.session_state['user']['id'],))
                    res = cur.fetchone()
                    if res: bal = float(res[0])
                    conn.close()
                
                use_wallet = st.checkbox(f"Use Wallet (Bal: ₹{bal:,.2f})")
                deduct = min(bal, gross) if use_wallet else 0.0
                pay_cash = gross - deduct
                
                if deduct > 0: st.info(f"Wallet Applied: -₹{deduct:,.2f}")
                
                if st.button("CONFIRM BOOKING", type="primary", use_container_width=True):
                    if not g_name or not g_mob:
                        st.error("Please enter guest details")
                    else:
                        # Prepare Data
                        h_meta = {
                            "name": h['name'], "city": meta['city'], 
                            "check_in": meta['check_in'], "check_out": meta['check_out'],
                            "rooms": meta['rooms'], "adults": meta['adults'],
                            "room_type": selected_room_name, "special_request": req
                        }
                        guest = {"name": g_name, "mobile": g_mob, "email": g_mail}
                        pay = {
                            "type": "UPI/Card", "wallet_used": deduct, "cash_paid": pay_cash,
                            "discount": disc, "taxes": tax
                        }
                        
                        with st.spinner("Confirming with Hotel..."):
                            ok, msg = hotels.book_hotel(st.session_state['user']['id'], h_meta, guest, pay, gross)
                        
                        if ok:
                            st.success("Booking Successful!")
                            
                            # Generate PDF
                            ref = f"HTL-{st.session_state['user']['id']}-{datetime.now().strftime('%M%S')}"
                            pdf = generate_hotel_voucher(ref, h, guest, h_meta, pay)
                            
                            st.download_button("Download Voucher", pdf, f"Voucher_{ref}.pdf", mime="application/pdf")
                        else:
                            st.error(msg)