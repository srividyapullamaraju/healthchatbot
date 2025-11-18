import telegram
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
import logging

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = "8278025927:AAEvKuqB6I-5htxxnyn0k93GEvRUjp74kRQ"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a message when the command /start is issued."""
    await update.message.reply_text('Bot is working!')

async def report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /report command"""
    await update.message.reply_text('Report command is working!')

async def track(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /track command"""
    await update.message.reply_text('Track command is working!')

async def trends(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /trends command"""
    await update.message.reply_text('Trends command is working!')

def main():
    """Start the bot."""
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("report", report))
    application.add_handler(CommandHandler("track", track))
    application.add_handler(CommandHandler("trends", trends))
    
    # Run the bot
    application.run_polling()

if __name__ == '__main__':
    main()
