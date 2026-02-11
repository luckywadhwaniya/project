import google.generativeai as genai
import json
import time

# --- CONFIGURATION ---
GEMINI_API_KEY = "AIzaSyDOgeKO2uT-QdEIxVnv-OUmTBUz5UUOuHE" 
genai.configure(api_key=GEMINI_API_KEY)

def generate_trip_plan(destination, days, travelers, interests="Sightseeing, Culture, Food"):
    model = genai.GenerativeModel('gemini-2.0-flash')
    
    prompt = f"""
    Plan a {days}-day trip to {destination} for {travelers} people.
    Output STRICT JSON (no markdown):
    {{
        "trip_title": "Title",
        "total_activity_cost_per_person": 3000,
        "itinerary": [
            {{ "day": 1, "title": "Arrival", "details": "Check-in and visit local spots." }}
        ]
    }}
    """
    try:
        response = model.generate_content(prompt)
        clean_text = response.text.replace('```json', '').replace('```', '').strip()
        return json.loads(clean_text), None
    except Exception as e:
        return None, str(e)