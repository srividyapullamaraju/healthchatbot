#!/usr/bin/env python3
import sys
import os
import logging

# Configure logging to see what's happening
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot_debug.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

print("=== Starting Bot with Debug ===")
logger.info("Starting bot initialization...")

try:
    # Import the bot module
    logger.info("Importing medical_bot...")
    import medical_bot
    
    # Check token
    logger.info("Checking bot token...")
    if hasattr(medical_bot, 'TELEGRAM_BOT_TOKEN'):
        token = medical_bot.TELEGRAM_BOT_TOKEN
        logger.info(f"Token found: {token[:10]}...")
    else:
        logger.error("Token not found!")
        sys.exit(1)
    
    # Start the bot
    logger.info("Starting bot main function...")
    medical_bot.main()
    
except KeyboardInterrupt:
    logger.info("Bot stopped by user")
except Exception as e:
    logger.error(f"Bot failed to start: {e}")
    import traceback
    logger.error(traceback.format_exc())
    sys.exit(1)

print("=== Bot Ended ===")
