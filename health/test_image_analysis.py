#!/usr/bin/env python3
"""
Test script to verify Gemini Vision API is working
"""
import google.generativeai as genai
from PIL import Image
import io

# Your Gemini API key
GEMINI_API_KEY = "AIzaSyAQInYwi9JTBtR0YEFY7B-BkGqek1Wl-Jk"

def test_vision_api():
    """Test the Gemini Vision API with a simple test"""
    try:
        # Configure Gemini
        genai.configure(api_key=GEMINI_API_KEY)
        vision_model = genai.GenerativeModel('models/gemini-2.5-flash')
        
        # Create a simple test image (1x1 pixel)
        test_image = Image.new('RGB', (100, 100), color='red')
        
        # Test prompt
        prompt = "What do you see in this image?"
        
        print("Testing Gemini Vision API...")
        response = vision_model.generate_content([prompt, test_image])
        
        print("✅ Vision API Working!")
        print(f"Response: {response.text}")
        return True
        
    except Exception as e:
        print(f"❌ Vision API Error: {str(e)}")
        return False

if __name__ == "__main__":
    test_vision_api()
