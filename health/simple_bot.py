import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Telegram Bot Token
TELEGRAM_BOT_TOKEN = "8278025927:AAEvKuqB6I-5htxxnyn0k93GEvRUjp74kRQ"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command"""
    await update.message.reply_text(
        "🏥 Medical Symptom Checker Bot\n\n"
        "Welcome! I can help you assess your symptoms.\n\n"
        "Please describe your main symptom or health concern:"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle user messages"""
    user_message = update.message.text
    logger.info(f"Received message: {user_message}")
    
    # Simple response for testing
    await update.message.reply_text(
        f"I received your message: '{user_message}'\n\n"
        "This is a test version. The full AI-powered symptom checker will be available soon.\n\n"
        "For now, please consult a healthcare professional for medical advice."
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Help command"""
    await update.message.reply_text(
        "🏥 Medical Symptom Checker Bot\n\n"
        "Commands:\n"
        "/start - Start the consultation\n"
        "/help - Show this help message\n\n"
        "⚠ Disclaimer: This is for testing only. Always consult a healthcare professional."
    )

def main():
    """Start the bot"""
    logger.info("Starting Simple Medical Bot...")
    
    # Create Application
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    logger.info("🤖 Simple Medical Bot is running!")
    print("🤖 Simple Medical Bot is running...")
    print("Send /start to your bot to begin!")
    
    # Start polling
    application.run_polling()

if __name__ == "__main__":
    main()
