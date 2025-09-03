"""
Cleanup Handler for CleanAcc Bot
Repository: https://github.com/MeherMankar/CleanAcc
Developer: @MeherMankar
"""

import asyncio
import logging
from aiogram import Router, types
from aiogram.fsm.context import FSMContext
from datetime import datetime

from database import Database
from keyboards.inline import get_cleanup_menu, get_cleanup_confirmation, get_back_to_cabinet
from services.cleanup_service import EnhancedCleanupService
from states.states import CleanupStates
from utils.validation import InputValidator, ValidationError, SecurityValidator

logger = logging.getLogger(__name__)
router = Router()


@router.callback_query(lambda c: c.data.startswith("cleanup_session_"))
async def start_cleanup_for_session(callback: types.CallbackQuery, state: FSMContext):
    """Start cleanup process for specific session with validation"""
    try:
        session_id = int(callback.data.split("_")[-1])
    except (ValueError, IndexError):
        await callback.answer("❌ Invalid session ID!")
        return
    
    # Validate session ownership
    session = await Database.get_session_by_id(session_id)
    if not session:
        await callback.answer("❌ Session not found!")
        return
    
    # Check if user owns this session
    user_sessions = await Database.get_user_sessions(callback.from_user.id)
    if not any(s['id'] == session_id for s in user_sessions):
        await callback.answer("❌ Access denied!")
        logger.warning(f"User {callback.from_user.id} attempted to access session {session_id}")
        return
    
    # Check rate limit
    if not await Database.check_rate_limit(callback.from_user.id):
        await callback.answer("⚠️ Too many requests. Please wait.", show_alert=True)
        return
    
    await state.update_data(selected_session_id=session_id)
    await show_cleanup_menu(callback, state)


async def show_cleanup_menu(callback: types.CallbackQuery, state: FSMContext):
    """Show cleanup menu with enhanced options"""
    data = await state.get_data()
    session_id = data.get('selected_session_id')
    
    session = await Database.get_session_by_id(session_id)
    if not session:
        await callback.answer("❌ Session not found!")
        return
    
    # Validate session
    if not await Database.validate_session(session_id):
        await callback.message.edit_text(
            "⚠️ Session validation failed. Please re-add this account.",
            reply_markup=get_back_to_cabinet()
        )
        return
    
    cleanup_text = f"""
🧹 <b>Account Cleanup</b>

📞 Account: {session['phone_number']}
📱 Device: {session.get('device_name', 'Unknown')}
🔒 Status: {'✅ Valid' if session.get('is_valid', True) else '❌ Invalid'}

Choose what to clean:

✅ - selected for cleanup
❌ - not selected

⚠️ <b>Warning:</b> This action cannot be undone!

Current settings:
"""
    
    # Get current cleanup settings with defaults
    cleanup_settings = data.get('cleanup_settings', {
        'personal_chats': False,
        'bot_chats': False,
        'groups': False,
        'channels': False,
        'contacts': False,
        'telegram_chat': False,
        'spambot_chat': False
    })
    
    await state.update_data(cleanup_settings=cleanup_settings)
    
    await callback.message.edit_text(
        cleanup_text,
        reply_markup=get_cleanup_menu(cleanup_settings)
    )
    
    await state.set_state(CleanupStates.selecting_options)


@router.callback_query(CleanupStates.selecting_options, lambda c: c.data.startswith("toggle_"))
async def toggle_cleanup_option(callback: types.CallbackQuery, state: FSMContext):
    """Toggle cleanup option with validation"""
    try:
        option = callback.data.split("_", 1)[1]
    except IndexError:
        await callback.answer("❌ Invalid option!")
        return
    
    # Validate option
    valid_options = {
        'personal_chats', 'bot_chats', 'groups', 
        'channels', 'contacts', 'telegram_chat', 'spambot_chat'
    }
    
    if option not in valid_options:
        await callback.answer("❌ Invalid cleanup option!")
        return
    
    data = await state.get_data()
    cleanup_settings = data.get('cleanup_settings', {})
    
    # Toggle option
    cleanup_settings[option] = not cleanup_settings.get(option, False)
    
    await state.update_data(cleanup_settings=cleanup_settings)
    
    # Update keyboard
    session_id = data.get('selected_session_id')
    session = await Database.get_session_by_id(session_id)
    
    cleanup_text = f"""
🧹 <b>Account Cleanup</b>

📞 Account: {session['phone_number']}
📱 Device: {session.get('device_name', 'Unknown')}

Choose what to clean:

✅ - selected for cleanup
❌ - not selected

⚠️ <b>Warning:</b> This action cannot be undone!

Current settings:
"""
    
    await callback.message.edit_text(
        cleanup_text,
        reply_markup=get_cleanup_menu(cleanup_settings)
    )


@router.callback_query(CleanupStates.selecting_options, lambda c: c.data == "preview_cleanup")
async def preview_cleanup(callback: types.CallbackQuery, state: FSMContext):
    """Show cleanup preview before execution"""
    data = await state.get_data()
    cleanup_settings = data.get('cleanup_settings', {})
    session_id = data.get('selected_session_id')
    
    session = await Database.get_session_by_id(session_id)
    
    # Validate settings
    try:
        validated_settings = InputValidator.validate_cleanup_settings(cleanup_settings)
    except ValidationError as e:
        await callback.answer(f"❌ {str(e)}")
        return
    
    # Show loading message
    await callback.message.edit_text(
        "🔍 Analyzing account data...\n⏳ This may take a moment",
        reply_markup=None
    )
    
    # Get preview
    cleanup_service = EnhancedCleanupService()
    try:
        preview = await cleanup_service.get_cleanup_preview(session, validated_settings)
        
        if 'error' in preview:
            await callback.message.edit_text(
                f"❌ Preview error: {preview['error']}",
                reply_markup=get_back_to_cabinet()
            )
            return
        
        # Format preview text
        preview_text = f"""
🔍 <b>Cleanup Preview</b>

📞 Account: {session['phone_number']}

<b>Items to be cleaned:</b>
"""
        
        if validated_settings.get('personal_chats') and preview.get('personal_chats'):
            preview_text += f"💬 Personal chats: {len(preview['personal_chats'])}\n"
            
        if validated_settings.get('bot_chats') and preview.get('bot_chats'):
            preview_text += f"🤖 Bot chats: {len(preview['bot_chats'])}\n"
            
        if validated_settings.get('groups') and preview.get('groups'):
            preview_text += f"👥 Groups: {len(preview['groups'])}\n"
            
        if validated_settings.get('channels') and preview.get('channels'):
            preview_text += f"📺 Channels: {len(preview['channels'])}\n"
            
        if validated_settings.get('contacts'):
            preview_text += f"📞 Contacts: {preview.get('contacts_count', 0)}\n"
        
        preview_text += f"""

⚠️ <b>This action cannot be undone!</b>
Are you sure you want to proceed?
"""
        
        # Create confirmation keyboard
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Yes, proceed", callback_data="confirm_cleanup"),
                InlineKeyboardButton(text="❌ Cancel", callback_data="cancel_cleanup")
            ],
            [InlineKeyboardButton(text="🔙 Back to settings", callback_data="back_to_settings")]
        ])
        
        await callback.message.edit_text(preview_text, reply_markup=keyboard)
        await state.set_state(CleanupStates.confirming)
        
    except Exception as e:
        logger.error(f"Preview error: {e}")
        await callback.message.edit_text(
            "❌ Failed to generate preview. Please try again.",
            reply_markup=get_back_to_cabinet()
        )


@router.callback_query(CleanupStates.selecting_options, lambda c: c.data == "start_cleanup")
async def start_cleanup_confirmation(callback: types.CallbackQuery, state: FSMContext):
    """Direct cleanup start (legacy support)"""
    await preview_cleanup(callback, state)


@router.callback_query(CleanupStates.confirming, lambda c: c.data == "back_to_settings")
async def back_to_settings(callback: types.CallbackQuery, state: FSMContext):
    """Return to cleanup settings"""
    await state.set_state(CleanupStates.selecting_options)
    await show_cleanup_menu(callback, state)


@router.callback_query(CleanupStates.confirming, lambda c: c.data == "confirm_cleanup")
async def confirm_cleanup(callback: types.CallbackQuery, state: FSMContext):
    """Confirm and start cleanup with enhanced tracking"""
    data = await state.get_data()
    cleanup_settings = data.get('cleanup_settings', {})
    session_id = data.get('selected_session_id')
    
    session = await Database.get_session_by_id(session_id)
    
    # Final validation
    try:
        validated_settings = InputValidator.validate_cleanup_settings(cleanup_settings)
        InputValidator.validate_session_data(session)
    except ValidationError as e:
        await callback.message.edit_text(
            f"❌ Validation error: {str(e)}",
            reply_markup=get_back_to_cabinet()
        )
        return
    
    # Security check
    if SecurityValidator.check_suspicious_activity(
        callback.from_user.id, "cleanup_start", str(session_id)
    ):
        await callback.message.edit_text(
            "⚠️ Security check failed. Please contact support.",
            reply_markup=get_back_to_cabinet()
        )
        return
    
    await callback.message.edit_text(
        f"🚀 <b>Starting cleanup for account {session['phone_number']}</b>\n\n"
        "⏳ Connecting to account...\n"
        "📊 Progress will be shown below",
        reply_markup=None
    )
    
    # Create enhanced cleanup service
    cleanup_service = EnhancedCleanupService()
    
    try:
        # Enhanced progress callback with real-time updates
        last_update_time = datetime.now()
        
        async def enhanced_progress_callback(text):
            nonlocal last_update_time
            current_time = datetime.now()
            
            # Throttle updates to avoid rate limits
            if (current_time - last_update_time).total_seconds() < 2:
                return
            
            try:
                await callback.message.edit_text(
                    f"🚀 <b>Cleaning account {session['phone_number']}</b>\n\n{text}",
                    reply_markup=None
                )
                last_update_time = current_time
            except Exception as e:
                logger.debug(f"Progress update error: {e}")
        
        # Start cleanup with enhanced service
        result = await cleanup_service.cleanup_account(
            session, 
            validated_settings,
            progress_callback=enhanced_progress_callback
        )
        
        # Show detailed results
        result_text = f"""
✅ <b>Cleanup completed!</b>

📞 Account: {session['phone_number']}

📊 <b>Results:</b>
{result}

🔒 All operations completed securely
⏱️ Session remains valid for future use
"""
        
        try:
            await callback.message.edit_text(
                result_text,
                reply_markup=get_back_to_cabinet()
            )
        except Exception:
            # If edit fails, send new message
            await callback.message.answer(
                result_text,
                reply_markup=get_back_to_cabinet()
            )
        
        # Log successful cleanup
        await Database.log_user_activity(
            callback.from_user.id, 
            "cleanup_completed", 
            f"Session {session_id}: {len([k for k, v in validated_settings.items() if v])} operations"
        )
        
    except Exception as e:
        logger.error(f"Cleanup error for session {session_id}: {e}")
        
        error_text = f"""
❌ <b>Cleanup error!</b>

📞 Account: {session['phone_number']}

🚫 Error: {str(e)}

💡 <b>Possible solutions:</b>
• Check your internet connection
• Verify account is still active
• Try again in a few minutes
• Contact support if problem persists
"""
        
        try:
            await callback.message.edit_text(
                error_text,
                reply_markup=get_back_to_cabinet()
            )
        except Exception:
            await callback.message.answer(
                error_text,
                reply_markup=get_back_to_cabinet()
            )
        
        # Log error
        await Database.log_user_activity(
            callback.from_user.id, 
            "cleanup_error", 
            f"Session {session_id}: {str(e)}"
        )
    
    await state.clear()


@router.callback_query(CleanupStates.confirming, lambda c: c.data == "cancel_cleanup")
async def cancel_cleanup(callback: types.CallbackQuery, state: FSMContext):
    """Cancel cleanup and return to menu"""
    await Database.log_user_activity(
        callback.from_user.id, "cleanup_cancelled"
    )
    
    await state.set_state(CleanupStates.selecting_options)
    await show_cleanup_menu(callback, state)


# Add preview button to cleanup menu
def get_enhanced_cleanup_menu(cleanup_settings):
    """Enhanced cleanup menu with preview option"""
    from keyboards.inline import get_cleanup_menu
    from aiogram.types import InlineKeyboardButton
    
    # Get base menu
    menu = get_cleanup_menu(cleanup_settings)
    
    # Add preview button before start cleanup
    preview_button = [InlineKeyboardButton(text="🔍 Preview Changes", callback_data="preview_cleanup")]
    menu.inline_keyboard.insert(-2, preview_button)  # Insert before last 2 rows
    
    return menu