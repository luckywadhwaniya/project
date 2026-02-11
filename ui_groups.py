import streamlit as st
import groups

def show_page():
    st.header("👥 Group Budget Splitter")
    
    user_id = st.session_state['user']['id']
    my_groups = groups.get_user_groups(user_id)
    
    tab1, tab2 = st.tabs(["My Groups", "Create New Group"])
    
    with tab1:
        if not my_groups:
            st.info("You haven't created any groups yet.")
        else:
            group_names = [g['name'] for g in my_groups]
            selected_g_name = st.selectbox("Select Group", group_names)
            
            # Find the full group object
            group = next(g for g in my_groups if g['name'] == selected_g_name)
            
            st.divider()
            col1, col2 = st.columns([2, 1])
            with col1:
                st.subheader(f"Group: {group['name']}")
                st.write(f"**Members**: {', '.join(group['members'])}")
                
                # Add Expense Form
                with st.expander("➕ Add Expense"):
                    with st.form("add_exp"):
                        payer = st.selectbox("Paid By", group['members'])
                        amount = st.number_input("Amount", min_value=1.0)
                        desc = st.text_input("Description")
                        if st.form_submit_button("Add"):
                            if groups.add_expense(group['id'], payer, amount, desc):
                                st.success("Expense added!")
                                st.rerun()
                                
                # Expense List
                st.write("### Expenses")
                if not group['expenses']:
                    st.write("No expenses added yet.")
                else:
                    for exp in group['expenses']:
                        st.write(f"- **{exp['payer']}** paid ₹{exp['amount']} for *{exp['desc']}*")

            with col2:
                # Settlement Logic
                st.subheader("Balances")
                split_data = groups.calculate_split(group)
                if split_data:
                    st.metric("Total Spent", f"₹{split_data['total']}")
                    st.metric("Per Person", f"₹{split_data['per_person']:.2f}")
                    
                    st.write("#### Who owes what?")
                    for member, balance in split_data['balances'].items():
                        if balance > 0:
                            st.write(f"🟩 **{member}** gets back ₹{balance:.2f}")
                        elif balance < 0:
                            st.write(f"🟥 **{member}** owes ₹{abs(balance):.2f}")
                        else:
                            st.write(f"⬜ **{member}** is settled")

    with tab2:
        st.subheader("Create a New Trip Group")
        g_name = st.text_input("Group Name")
        members_str = st.text_area("Members (comma separated)", "Me, Alice, Bob")
        
        if st.button("Create Group"):
            members = [m.strip() for m in members_str.split(',') if m.strip()]
            if groups.create_group(g_name, user_id, members):
                st.success(f"Group '{g_name}' created!")
                st.rerun()
            else:
                st.error("Failed to create group.")
