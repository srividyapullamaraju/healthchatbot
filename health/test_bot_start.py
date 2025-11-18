#!/usr/bin/env python3
import sys
import os
sys.stdout.reconfigure(line_buffering=True)

print("=== Bot Start Test ===")
print(f"Python version: {sys.version}")
print(f"Current directory: {os.getcwd()}")

try:
    # Test imports
    print("Testing imports...")
    import medical_bot
    print("✅ medical_bot imported successfully")
    
    # Check if token exists
    if hasattr(medical_bot, 'TELEGRAM_BOT_TOKEN'):
        print(f"✅ Token found: {medical_bot.TELEGRAM_BOT_TOKEN[:10]}...")
    else:
        print("❌ Token not found")
    
    # Test main function exists
    if hasattr(medical_bot, 'main'):
        print("✅ main function exists")
        print("✅ Bot is ready to start")
        print("To run the bot, execute: python medical_bot.py")
    else:
        print("❌ main function not found")
        
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()

print("=== Test Complete ===")
