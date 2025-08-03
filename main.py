#!/usr/bin/env python3
"""
Main entry point for the Telegram Medical Quiz Bot
"""
import asyncio
import logging
import os
from bot import MedicalQuizBot

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

def main():
    """Main function to start the bot"""
    # Get bot token from environment variables
    bot_token = os.getenv('TELEGRAM_BOT_TOKEN', '7845063416:AAHkMmQX-wqfn73EMajCj9_USGVzCoXBfNk')
    
    if not bot_token:
        logger.error("TELEGRAM_BOT_TOKEN environment variable is required")
        return
    
    # Initialize and start the bot
    bot = MedicalQuizBot(bot_token)
    
    try:
        logger.info("Starting Medical Quiz Bot...")
        bot.app.run_polling()
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Bot encountered an error: {e}")

if __name__ == '__main__':
    main()
