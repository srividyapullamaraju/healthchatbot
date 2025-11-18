import requests

# Test if the bot token is valid
token = "8278025927:AAEvKuqB6I-5htxxnyn0k93GEvRUjp74kRQ"

try:
    response = requests.get(f"https://api.telegram.org/bot{token}/getMe")
    data = response.json()
    
    if data.get("ok"):
        bot_info = data["result"]
        print(f"✅ Bot is valid!")
        print(f"🤖 Bot Name: {bot_info['first_name']}")
        print(f"👤 Username: @{bot_info['username']}")
        print(f"🆔 Bot ID: {bot_info['id']}")
        print(f"🔗 Link: https://t.me/{bot_info['username']}")
    else:
        print(f"❌ Bot error: {data.get('description', 'Unknown error')}")
        
except Exception as e:
    print(f"❌ Error checking bot: {e}")
