import google.generativeai as genai
import json
import time

# PASTE YOUR KEY HERE
GEMINI_API_KEY = "AIzaSyBFCE4XuoOK_8G0Qe-rGLQPl3YZqLHmz8o" 
genai.configure(api_key=GEMINI_API_KEY)

def get_ai_mood_suggestions(mood_text):
    # 1. DEFINE THE MODEL
    model = genai.GenerativeModel('gemini-2.0-flash')
    
    prompt = f"""
    Suggest 3 unique travel destinations in India (or nearby) for someone who says: "{mood_text}".
    Output STRICT JSON (no markdown):
    [ {{ "city": "City Name", "why": "Reason", "activity": "Activity" }} ]
    """
    
    # 2. RETRY LOGIC
    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = model.generate_content(prompt)
            clean_text = response.text.replace('```json', '').replace('```', '').strip()
            return json.loads(clean_text)
        except Exception as e:
            if "429" in str(e):
                time.sleep((2 ** attempt) + 1)
            else:
                return []
                
    return []