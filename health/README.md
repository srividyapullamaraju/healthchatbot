# Medical Symptom Checker Telegram Bot

A Telegram bot that uses Google's Gemini AI to provide medical symptom assessments through conversational questionnaires.

## Features

- 🏥 Interactive symptom assessment via Telegram
- 🤖 Powered by Google Gemini AI for intelligent questioning
- 📋 Structured conversation flow (5-7 questions)
- 🔍 Comprehensive diagnosis with severity assessment
- ⚠️ Medical disclaimers and safety warnings
- 🚨 Emergency symptom identification

## Setup Instructions

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Get API Keys

**Telegram Bot Token:**
1. Talk to [@BotFather](https://t.me/botfather) on Telegram
2. Create a new bot with `/newbot`
3. Copy the bot token

**Gemini API Key:**
1. Visit [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Create a new API key
3. Copy the API key

### 3. Configure the Bot

Edit `medical_bot.py` and replace the placeholder API keys:

```python
TELEGRAM_BOT_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN"
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
```

### 4. Run the Bot

```bash
python medical_bot.py
```

## How It Works

1. User sends `/start` to begin consultation
2. Bot asks for initial symptom description
3. AI generates follow-up questions (5-7 total)
4. After sufficient information, AI provides comprehensive assessment
5. Assessment includes:
   - Possible conditions
   - Reasoning
   - Severity rating
   - Recommendations
   - Warning signs
   - Self-care tips

## Bot Commands

- `/start` - Begin new symptom consultation
- `/cancel` - Cancel current consultation

## Important Notes

⚠️ **DISCLAIMER**: This bot is for educational purposes only and is NOT a substitute for professional medical advice. Always consult a qualified healthcare provider for proper diagnosis and treatment.

## Requirements

- Python 3.7+
- Telegram Bot Token
- Google Gemini API Key
- Internet connection

## File Structure

```
health/
├── medical_bot.py      # Main bot code
├── requirements.txt    # Python dependencies
└── README.md          # This file
```

## Troubleshooting

**Common Issues:**
- Ensure both API keys are correctly set
- Check internet connection
- Verify Telegram bot token is valid
- Make sure Gemini API key has sufficient quota

**Logs**: The bot provides detailed logging for debugging purposes.
