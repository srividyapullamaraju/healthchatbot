#!/usr/bin/env python3
"""
Test script to verify Gemini API is working
"""
import google.generativeai as genai

# Replace with your actual Gemini API key
GEMINI_API_KEY = "AIzaSyAQInYwi9JTBtR0YEFY7B-BkGqek1Wl-Jk"

def test_gemini_api():
    """Test the Gemini API with a simple request"""
    try:
        # Configure Gemini
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel('models/gemini-2.5-flash')
        
        # Test prompt
        test_prompt = "What are 3 common symptoms of flu?"
        
        print("Testing Gemini API...")
        response = model.generate_content(test_prompt)
        
        print("✅ API Working!")
        print(f"Response: {response.text}")
        return True
        
    except Exception as e:
        print(f"❌ API Error: {str(e)}")
        if "API_KEY" in str(e) or "invalid" in str(e).lower():
            print("\nPlease check your Gemini API key.")
            print("Get your key from: https://makersuite.google.com/app/apikey")
        return False

if __name__ == "__main__":
    test_gemini_api()
