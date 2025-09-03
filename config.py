"""
CleanAcc Bot Configuration
Repository: https://github.com/MeherMankar/CleanAcc
Developer: @MeherMankar
"""

import os
from dotenv import load_dotenv
import logging
from typing import List

# Load environment variables from .env file
load_dotenv()

# Validation functions
def validate_config():
    """Validate configuration on startup"""
    errors = []
    
    if not BOT_TOKEN:
        errors.append("BOT_TOKEN is required")
    if not API_ID or API_ID == 0:
        errors.append("API_ID is required")
    if not API_HASH:
        errors.append("API_HASH is required")
    if not ADMIN_IDS:
        errors.append("At least one ADMIN_ID is required")
    
    if errors:
        raise ValueError(f"Configuration errors: {', '.join(errors)}")
    
    logging.info("Configuration validated successfully")

# Basic bot settings - NEVER commit real tokens
BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# Telegram API settings
API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")

# Redis settings
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")

# Database settings
DATABASE_PATH = os.getenv("DATABASE_PATH", "bot_database.db")
DATABASE_POOL_SIZE = int(os.getenv("DATABASE_POOL_SIZE", "10"))

# Sessions folder
SESSIONS_DIR = os.getenv("SESSIONS_DIR", "sessions")

# Administrator list
ADMIN_IDS: List[int] = [int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()]

# URL for proxy list
PROXY_LIST_URL = os.getenv("PROXY_LIST_URL", "")

# Proxy update interval (in seconds)
PROXY_UPDATE_INTERVAL = int(os.getenv("PROXY_UPDATE_INTERVAL", "1800"))

# Rate limiting
RATE_LIMIT_REQUESTS = int(os.getenv("RATE_LIMIT_REQUESTS", "10"))
RATE_LIMIT_WINDOW = int(os.getenv("RATE_LIMIT_WINDOW", "60"))

# Cleanup settings
MAX_CLEANUP_BATCH_SIZE = int(os.getenv("MAX_CLEANUP_BATCH_SIZE", "50"))
CLEANUP_DELAY_SECONDS = float(os.getenv("CLEANUP_DELAY_SECONDS", "0.5"))

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE = os.getenv("LOG_FILE", "bot.log")

# Validate configuration on import
validate_config()
