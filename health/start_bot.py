#!/usr/bin/env python3
import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=== Medical Bot Starter ===")
print(f"Python: {sys.version}")
print(f"Directory: {os.getcwd()}")

try:
    # Test basic imports
    print("Testing imports...")
    import telegram
    import google.generativeai
    print("✅ Core libraries available")
    
    # Import bot
    print("Importing bot...")
    import medical_bot
    print("✅ Bot imported")
    
    # Check token
    token = getattr(medical_bot, 'TELEGRAM_BOT_TOKEN', None)
    if token:
        print(f"✅ Token: {token[:10]}...")
    else:
        print("❌ No token found")
        exit(1)
    
    # Run bot
    print("🚀 Starting bot...")
    print("Press Ctrl+C to stop")
    print("=" * 50)
    
    # Start the bot
    medical_bot.main()
    
except KeyboardInterrupt:
    print("\n👋 Bot stopped by user")
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
    input("Press Enter to exit...")
