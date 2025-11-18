#!/usr/bin/env python3
"""
Quick fix for common bot startup issues
"""

import subprocess
import sys
import os

def run_command(cmd):
    """Run command and return result"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        return result.returncode == 0, result.stdout, result.stderr
    except Exception as e:
        return False, "", str(e)

def main():
    print("=== Medical Bot Quick Fix ===\n")
    
    # 1. Check if we're in the right directory
    current_dir = os.getcwd()
    expected_dir = r"c:\Users\SriVidya\Desktop\health"
    
    if current_dir.lower() != expected_dir.lower():
        print(f"❌ Wrong directory. You're in: {current_dir}")
        print(f"Expected: {expected_dir}")
        print("\nChanging to correct directory...")
        os.chdir(expected_dir)
        print(f"✅ Now in: {os.getcwd()}")
    
    # 2. Check Python
    print("\n1. Checking Python...")
    success, out, err = run_command("python --version")
    if success:
        print(f"✅ {out.strip()}")
    else:
        print(f"❌ Python error: {err}")
        return
    
    # 3. Check if bot file exists
    print("\n2. Checking bot file...")
    if os.path.exists("medical_bot.py"):
        print("✅ medical_bot.py found")
    else:
        print("❌ medical_bot.py not found!")
        return
    
    # 4. Check syntax
    print("\n3. Checking syntax...")
    success, out, err = run_command("python -m py_compile medical_bot.py")
    if success:
        print("✅ Syntax OK")
    else:
        print(f"❌ Syntax error: {err}")
        return
    
    # 5. Check dependencies
    print("\n4. Checking dependencies...")
    deps = ["python-telegram-bot", "google-generativeai", "langdetect"]
    for dep in deps:
        success, out, err = run_command(f"pip show {dep}")
        if success:
            print(f"✅ {dep}")
        else:
            print(f"❌ {dep} - Installing...")
            run_command(f"pip install {dep}")
    
    # 6. Try to run bot
    print("\n5. Starting bot...")
    print("Press Ctrl+C to stop the bot")
    print("=" * 50)
    
    try:
        # Run bot directly
        exec(open("medical_bot.py").read())
    except KeyboardInterrupt:
        print("\n👋 Bot stopped")
    except Exception as e:
        print(f"\n❌ Bot error: {e}")
        print("\nPossible fixes:")
        print("1. Check your internet connection")
        print("2. Verify your Telegram bot token")
        print("3. Make sure Telegram is accessible in your region")
        input("\nPress Enter to exit...")

if __name__ == "__main__":
    main()
