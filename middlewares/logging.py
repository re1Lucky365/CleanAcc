import asyncio
import logging
from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery, TelegramObject
from datetime import datetime

from database import Database

logger = logging.getLogger(__name__)

class LoggingMiddleware(BaseMiddleware):
    """Logging middleware for user activity tracking"""
    
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        start_time = datetime.now()
        
        # Extract user info
        user_id = None
        username = None
        action = "unknown"
        details = None
        
        if isinstance(event, Message):
            user_id = event.from_user.id
            username = event.from_user.username
            action = "message"
            details = f"Text: {event.text[:100] if event.text else 'No text'}"
            
        elif isinstance(event, CallbackQuery):
            user_id = event.from_user.id
            username = event.from_user.username
            action = "callback"
            details = f"Data: {event.data}"
        
        # Log the request
        logger.info(
            f"User {user_id} (@{username}) - {action} - {details}"
        )
        
        try:
            # Execute handler
            result = await handler(event, data)
            
            # Log successful completion
            duration = (datetime.now() - start_time).total_seconds()
            logger.debug(f"Request completed in {duration:.2f}s")
            
            # Log to database (async, don't wait)
            if user_id:
                asyncio.create_task(
                    Database.log_user_activity(
                        user_id, action, details
                    )
                )
            
            return result
            
        except Exception as e:
            # Log error
            duration = (datetime.now() - start_time).total_seconds()
            logger.error(
                f"Request failed after {duration:.2f}s - User {user_id} - Error: {e}",
                exc_info=True
            )
            
            # Log error to database
            if user_id:
                asyncio.create_task(
                    Database.log_user_activity(
                        user_id, f"{action}_error", f"Error: {str(e)}"
                    )
                )
            
            raise