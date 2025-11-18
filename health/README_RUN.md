# How to Run Your Medical Bot

## Method 1: Direct Python (Recommended)
```bash
cd c:\Users\SriVidya\Desktop\health
python medical_bot.py
```

## Method 2: Using the Batch File
Double-click on `run_bot.bat` or run:
```bash
run_bot.bat
```

## Method 3: Using the Starter Script
```bash
python start_bot.py
```

## Method 4: PowerShell
```powershell
cd c:\Users\SriVidya\Desktop\health
python medical_bot.py
```

## If Bot Doesn't Start:

### 1. Check Dependencies
Run: `python check_dependencies.py`

### 2. Install Missing Dependencies
```bash
pip install python-telegram-bot google-generativeai langdetect requests geopy pdf2image
```

### 3. Check Python Version
Your bot requires Python 3.7 or higher. You have Python 3.13.3 ✅

### 4. Verify Token
Make sure your TELEGRAM_BOT_TOKEN in `medical_bot.py` is valid:
- Current token: `8278025927:AAEvKuqB6I-5htxxnyn0k93GEvRUjp74kRQ`

### 5. Check Internet Connection
The bot needs internet to connect to Telegram servers.

## Common Issues:

### "ModuleNotFoundError"
Install missing dependencies with pip.

### "Invalid token"
Get a new token from @BotFather on Telegram.

### "Proxy/Network issues"
Check if your network blocks Telegram.

## Bot Features Once Running:
- ✅ 17 commands available
- ✅ Multilingual support (5 languages)
- ✅ Image disease analysis
- ✅ Diet plans
- ✅ Health updates
- ✅ And much more!

## Test Commands:
- `/start` - Begin consultation
- `/scan` - Analyze medical images
- `/diet` - Get diet plans
- `/help` - See all commands

The bot should start and show "Bot started successfully" if everything is working.
