import logging
import asyncio
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.DEBUG  # Changed to DEBUG for more info
)
logger = logging.getLogger(__name__)

# Telegram Bot Token
TELEGRAM_BOT_TOKEN = "8278025927:AAEvKuqB6I-5htxxnyn0k93GEvRUjp74kRQ"

print(f"Starting bot with token: {TELEGRAM_BOT_TOKEN[:10]}...")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command"""
    user = update.effective_user
    logger.info(f"User {user.id} ({user.username}) started the bot")
    
    await update.message.reply_text(
        f"🏥 Medical Symptom Checker Bot\n\n"
        f"Hello {user.first_name}! Welcome!\n\n"
        f"I can help you assess your symptoms.\n\n"
        f"Please describe your main symptom or health concern:"
    )
    
    print(f"Sent welcome message to {user.username or user.id}")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle user messages"""
    user_message = update.message.text
    user = update.effective_user
    
    logger.info(f"Received message from {user.id}: {user_message}")
    print(f"Message from {user.username or user.id}: {user_message}")
    
    # Simple response for testing
    response = f"I received your message: '{user_message}'\n\n"
    response += "This is a test version. The full AI-powered symptom checker will be available soon.\n\n"
    response += "For now, please consult a healthcare professional for medical advice."
    
    await update.message.reply_text(response)
    print(f"Replied to {user.username or user.id}")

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
    logger.info("Starting Test Medical Bot...")
    print("🤖 Starting Test Medical Bot...")
    
    try:
        # Create Application
        application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
        print("✅ Application created successfully")
        
        # Add handlers
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CommandHandler("help", help_command))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        print("✅ Handlers added successfully")
        
        logger.info("🤖 Test Medical Bot is running!")
        print("🤖 Test Medical Bot is running!")
        print("📱 Send /start to your bot to begin!")
        
        # Start polling
        application.run_polling(drop_pending_updates=True)
        
    except Exception as e:
        logger.error(f"Failed to start bot: {e}")
        print(f"❌ Error starting bot: {e}")

if __name__ == "__main__":
    main()
