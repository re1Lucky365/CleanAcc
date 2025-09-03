#!/bin/bash

# CleanAcc Bot Startup Script

set -e

echo "🚀 Starting CleanAcc Bot..."

# Check if .env exists
if [ ! -f .env ]; then
    echo "❌ .env file not found!"
    echo "📝 Please copy .env.example to .env and configure it"
    exit 1
fi

# Load environment variables
export $(cat .env | grep -v '^#' | xargs)

# Validate required variables
required_vars=("BOT_TOKEN" "API_ID" "API_HASH" "ADMIN_IDS")
for var in "${required_vars[@]}"; do
    if [ -z "${!var}" ]; then
        echo "❌ Required environment variable $var is not set!"
        exit 1
    fi
done

# Create necessary directories
mkdir -p logs sessions data

# Check Python version
python_version=$(python3 --version 2>&1 | cut -d' ' -f2 | cut -d'.' -f1,2)
required_version="3.8"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "❌ Python $required_version or higher is required (found $python_version)"
    exit 1
fi

# Install dependencies if requirements.txt is newer than last install
if [ requirements.txt -nt .last_install ] || [ ! -f .last_install ]; then
    echo "📦 Installing/updating dependencies..."
    pip3 install -r requirements.txt
    touch .last_install
fi

# Check Redis connection
echo "🔍 Checking Redis connection..."
if ! redis-cli -h ${REDIS_HOST:-localhost} -p ${REDIS_PORT:-6379} ${REDIS_PASSWORD:+-a $REDIS_PASSWORD} ping > /dev/null 2>&1; then
    echo "❌ Cannot connect to Redis server!"
    echo "💡 Make sure Redis is running: redis-server"
    exit 1
fi

echo "✅ Redis connection OK"

# Set up logging
export PYTHONUNBUFFERED=1

# Start the bot with proper error handling
echo "🤖 Starting bot..."
python3 main.py

echo "👋 Bot stopped"