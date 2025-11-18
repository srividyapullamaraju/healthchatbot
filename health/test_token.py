#!/usr/bin/env python3
"""
Test if the Telegram bot token is valid
"""

import requests
import sys

# Your bot token
TOKEN = "8278025927:AAEvKuqB6I-5htxxnyn0k93GEvRUjp74kRQ"

def test_token():
    print(f"Testing token: {TOKEN[:10]}...")
    
    # Test bot info
    url = f"https://api.telegram.org/bot{TOKEN}/getMe"
    
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        
        if data.get("ok"):
            bot_info = data["result"]
            print(f"✅ Token is valid!")
            print(f"Bot name: {bot_info['first_name']}")
            print(f"Bot username: @{bot_info['username']}")
            print(f"Bot ID: {bot_info['id']}")
            return True
        else:
            print(f"❌ Token invalid: {data.get('description', 'Unknown error')}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Network error: {e}")
        print("Check your internet connection")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    if test_token():
        print("\n✅ Your bot should work!")
        print("Run: python medical_bot.py")
    else:
        print("\n❌ Get a new token from @BotFather on Telegram")
        print("Then update TELEGRAM_BOT_TOKEN in medical_bot.py")
    
    input("\nPress Enter to exit...")
