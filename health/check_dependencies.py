#!/usr/bin/env python3
print("=== Checking Dependencies ===")

dependencies = [
    'python-telegram-bot',
    'google-generativeai',
    'langdetect',
    'requests',
    'geopy',
    'pdf2image'
]

missing = []

for dep in dependencies:
    try:
        if dep == 'pdf2image':
            import pdf2image
        elif dep == 'python-telegram-bot':
            import telegram
        elif dep == 'google-generativeai':
            import google.generativeai
        elif dep == 'langdetect':
            from langdetect import detect
        elif dep == 'requests':
            import requests
        elif dep == 'geopy':
            from geopy.geocoders import Nominatim
        print(f"✅ {dep}")
    except ImportError as e:
        print(f"❌ {dep} - {e}")
        missing.append(dep)

if missing:
    print(f"\nMissing dependencies: {missing}")
    print("\nInstall with:")
    print("pip install python-telegram-bot google-generativeai langdetect requests geopy pdf2image")
else:
    print("\n✅ All dependencies installed!")

print("\n=== Checking Bot Token ===")
try:
    import medical_bot
    if hasattr(medical_bot, 'TELEGRAM_BOT_TOKEN'):
        token = medical_bot.TELEGRAM_BOT_TOKEN
        print(f"✅ Token found: {token[:10]}...")
    else:
        print("❌ Token not found in medical_bot.py")
except Exception as e:
    print(f"❌ Error importing medical_bot: {e}")

print("\n=== Complete ===")
