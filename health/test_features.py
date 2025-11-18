import telegram
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
import logging
from datetime import datetime

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = "8278025927:AAEvKuqB6I-5htxxnyn0k93GEvRUjp74kRQ"

# Test data storage
health_data = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send welcome message with all available commands"""
    commands = """
🏥 **Medical Bot Test Version**

Available Commands:
/start - Show this message
/track - Track health data (BP, Sugar, Sleep, Weight)
/trends - View health trends
/report - Analyze medical reports
/test - Test bot connectivity

Example usage:
/track bp 120/80
/track sugar 95
/track sleep 7.5
/track weight 70
"""
    await update.message.reply_text(commands)

async def test(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Test bot is responding"""
    await update.message.reply_text("✅ Bot is working! All features are active.")

async def track(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle health tracking command"""
    user_id = update.effective_user.id
    text = update.message.text.lower()
    
    # Initialize user data if not exists
    if user_id not in health_data:
        health_data[user_id] = {'bp': [], 'sugar': [], 'sleep': [], 'weight': []}
    
    # Parse the command
    parts = text.split()
    if len(parts) < 3:
        await update.message.reply_text(
            "📊 **Health Tracking**\n\n"
            "Usage:\n"
            "/track bp <systolic/diastolic> (e.g., /track bp 120/80)\n"
            "/track sugar <value> (e.g., /track sugar 95)\n"
            "/track sleep <hours> (e.g., /track sleep 7.5)\n"
            "/track weight <kg> (e.g., /track weight 70)"
        )
        return
    
    data_type = parts[1]
    value = parts[2]
    
    # Store the data
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    if data_type in ['bp', 'sugar', 'sleep', 'weight']:
        health_data[user_id][data_type].append({
            'value': value,
            'timestamp': timestamp
        })
        await update.message.reply_text(
            f"✅ **{data_type.upper()} Recorded**\n"
            f"Value: {value}\n"
            f"Time: {timestamp}\n\n"
            f"Use /trends to view your health trends."
        )
    else:
        await update.message.reply_text("❌ Invalid data type. Use: bp, sugar, sleep, or weight")

async def trends(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show health trends"""
    user_id = update.effective_user.id
    
    if user_id not in health_data or not any(health_data[user_id].values()):
        await update.message.reply_text(
            "📊 **No Data Yet**\n\n"
            "Start tracking your health data with /track command first!"
        )
        return
    
    trends_text = "📊 **Your Health Trends**\n\n"
    
    for data_type, records in health_data[user_id].items():
        if records:
            latest = records[-1]
            count = len(records)
            trends_text += f"**{data_type.upper()}**: {latest['value']} ({count} records)\n"
    
    trends_text += "\nUse /track to add more data."
    await update.message.reply_text(trends_text)

async def report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle medical report analysis command"""
    await update.message.reply_text(
        "📸 **Medical Report Analysis**\n\n"
        "I can analyze your medical reports!\n\n"
        "**How to use:**\n"
        "1. Take a photo of your report\n"
        "2. Send the photo in this chat\n"
        "3. I'll analyze it and explain in simple terms\n\n"
        "**Supported reports:**\n"
        "• Blood test reports\n"
        "• X-ray reports\n"
        "• Lab results\n"
        "• Medical documents\n\n"
        "⚠️ **Disclaimer**: This is AI analysis. Please consult your doctor!"
    )

async def analyze_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle photo messages for report analysis"""
    await update.message.reply_text(
        "🔍 **Analyzing Report**\n\n"
        "Photo received! In the full version, I would:\n"
        "• Extract text from the image\n"
        "• Analyze the medical data\n"
        "• Provide simple explanations\n"
        "• Highlight abnormal values\n"
        "• Give next step recommendations\n\n"
        "This is a test version - photo analysis is simulated."
    )

def main():
    """Start the bot"""
    print("🏥 Starting Test Bot with Report, Track, and Trends features...")
    
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # Add command handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("test", test))
    application.add_handler(CommandHandler("track", track))
    application.add_handler(CommandHandler("trends", trends))
    application.add_handler(CommandHandler("report", report))
    
    # Add photo handler for report analysis
    application.add_handler(MessageHandler(filters.PHOTO, analyze_photo))
    
    # Add error handler
    async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
        logger.error(f"Update {update} caused error {context.error}")
    
    application.add_error_handler(error_handler)
    
    print("✅ Bot is ready! All features are active:")
    print("  - /track: Health data tracking")
    print("  - /trends: View health trends")
    print("  - /report: Medical report analysis")
    print("  - Photo analysis: Enabled")
    
    application.run_polling()

if __name__ == '__main__':
    main()
