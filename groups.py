import database
import json

def seed_groups():
    conn = database.get_connection()
    if not conn: return
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS groups (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100),
            members JSON, -- List of names
            expenses JSON, -- List of {payer, amount, description}
            created_by INT
        )
    """)
    conn.commit()
    conn.close()

def create_group(name, user_id, members_list):
    conn = database.get_connection()
    if not conn: return False
    cursor = conn.cursor()
    try:
        members_json = json.dumps(members_list)
        expenses_json = json.dumps([])
        cursor.execute("INSERT INTO groups (name, members, expenses, created_by) VALUES (%s, %s, %s, %s)", 
                       (name, members_json, expenses_json, user_id))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(e)
        conn.close()
        return False

def get_user_groups(user_id):
    conn = database.get_connection()
    if not conn: return []
    cursor = conn.cursor(dictionary=True)
    # Simple check if created by user (for demo simplified)
    cursor.execute("SELECT * FROM groups WHERE created_by = %s", (user_id,))
    results = cursor.fetchall()
    conn.close()
    
    # helper to parse json
    for r in results:
        r['members'] = json.loads(r['members'])
        r['expenses'] = json.loads(r['expenses'])
    return results

def add_expense(group_id, payer, amount, desc):
    conn = database.get_connection()
    if not conn: return False
    cursor = conn.cursor(dictionary=True) 
    try:
        cursor.execute("SELECT expenses, members FROM groups WHERE id = %s", (group_id,))
        group = cursor.fetchone()
        if not group: return False
        
        current_expenses = json.loads(group['expenses'])
        current_expenses.append({"payer": payer, "amount": amount, "desc": desc})
        
        new_expenses_json = json.dumps(current_expenses)
        cursor.execute("UPDATE groups SET expenses = %s WHERE id = %s", (new_expenses_json, group_id))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(e)
        conn.close()
        return False

def calculate_split(group):
    # Total expense
    total = sum([float(e['amount']) for e in group['expenses']])
    members = group['members']
    if not members: return {}
    
    per_person = total / len(members)
    
    balances = {m: -per_person for m in members}
    
    for e in group['expenses']:
        if e['payer'] in balances:
            balances[e['payer']] += float(e['amount'])
            
    return {"total": total, "per_person": per_person, "balances": balances}
