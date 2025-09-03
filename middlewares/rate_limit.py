import asyncio
import logging
from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery, TelegramObject

from database import Database
import config

logger = logging.getLogger(__name__)

class RateLimitMiddleware(BaseMiddleware):
    """Rate limiting middleware to prevent abuse"""
    
    def __init__(self):
        self.user_locks: Dict[int, asyncio.Lock] = {}
    
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        # Extract user ID from different event types
        user_id = None
        if isinstance(event, (Message, CallbackQuery)):
            user_id = event.from_user.id
        
        if not user_id:
            return await handler(event, data)
        
        # Get or create lock for this user
        if user_id not in self.user_locks:
            self.user_locks[user_id] = asyncio.Lock()
        
        async with self.user_locks[user_id]:
            # Check rate limit
            if not await Database.check_rate_limit(user_id):
                logger.warning(f"Rate limit exceeded for user {user_id}")
                
                if isinstance(event, Message):
                    await event.answer(
                        "⚠️ You're sending requests too quickly. Please wait a moment and try again.",
                        show_alert=True
                    )
                elif isinstance(event, CallbackQuery):
                    await event.answer(
                        "⚠️ Too many requests. Please wait a moment.",
                        show_alert=True
                    )
                return
            
            # Check if user is banned
            user = await Database.get_user(user_id)
            if user and user.get('is_banned'):
                logger.info(f"Blocked request from banned user {user_id}")
                
                if isinstance(event, Message):
                    await event.answer("❌ Your account has been suspended.")
                elif isinstance(event, CallbackQuery):
                    await event.answer("❌ Account suspended", show_alert=True)
                return
            
            # Proceed with handler
            return await handler(event, data)