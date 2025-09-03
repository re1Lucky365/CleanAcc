"""
Authentication Handler for CleanAcc Bot
Repository: https://github.com/MeherMankar/CleanAcc
Developer: @MeherMankar
"""

import os
import random
import asyncio
import logging
from datetime import datetime, timedelta
from aiogram import Router, types
from aiogram.fsm.context import FSMContext
from telethon import TelegramClient
from telethon.errors import PhoneNumberInvalidError, SessionPasswordNeededError, PhoneCodeInvalidError, FloodWaitError

from database import Database
from keyboards.inline import get_auth_menu, get_digit_keyboard, get_back_to_main_menu
from keyboards.reply import get_cancel_keyboard
from states.states import AuthStates
from services.telegram_client import TelegramClientService
from utils.validation import InputValidator, ValidationError, SecurityValidator

logger = logging.getLogger(__name__)
router = Router()


@router.callback_query(lambda c: c.data == "add_account")
async def add_account_start(callback: types.CallbackQuery, state: FSMContext):
    """Start account addition process with enhanced validation"""
    # Check rate limit
    if not await Database.check_rate_limit(callback.from_user.id):
        await callback.answer("⚠️ Too many requests. Please wait.", show_alert=True)
        return
    
    await callback.message.edit_text(
        "📱 <b>Add New Account</b>\n\n"
        "Enter phone number in international format:\n"
        "Example: +1234567890\n\n"
        "⚠️ Make sure you have access to this phone number",
        reply_markup=get_back_to_main_menu()
    )
    await state.set_state(AuthStates.waiting_phone)
    
    # Log activity
    await Database.log_user_activity(
        callback.from_user.id, "add_account_started"
    )


@router.message(AuthStates.waiting_phone)
async def process_phone(message: types.Message, state: FSMContext):
    """Process entered phone number with enhanced validation"""
    try:
        phone = InputValidator.validate_phone_number(message.text)
    except ValidationError as e:
        await message.answer(
            f"❌ {str(e)}\n\n"
            "Please enter a valid phone number in international format:\n"
            "Example: +1234567890"
        )
        return
    
    # Check for suspicious activity
    if SecurityValidator.check_suspicious_activity(
        message.from_user.id, "phone_input", phone
    ):
        await message.answer("⚠️ Please contact support if you need assistance.")
        return
    
    # Check if account with this number already exists
    sessions = await Database.get_user_sessions(message.from_user.id)
    for session in sessions:
        if session['phone_number'] == phone:
            await message.answer(
                "❌ Account with this number is already added!\n"
                "Please use a different phone number or remove the existing session first."
            )
            await Database.log_user_activity(
                message.from_user.id, "duplicate_phone_attempt", phone
            )
            return
    
    await state.update_data(phone=phone)
    
    # Get tested proxy with fallback
    from main import global_proxy_manager
    proxy = None
    if global_proxy_manager:
        proxy = await global_proxy_manager.get_random_proxy()
        if proxy:
            logger.info(f"Using proxy {proxy['host']}:{proxy['port']} for {phone}")
        else:
            logger.warning(f"No working proxy available for {phone}")
    
    await state.update_data(proxy=proxy)
    
    # Create Telegram client with enhanced error handling
    client_service = TelegramClientService()
    try:
        client = await client_service.create_client(phone, proxy)
        await state.update_data(client=client)
        
        # Connect with timeout
        await asyncio.wait_for(client.connect(), timeout=30)
        
        # Send code with timeout and retry logic
        max_retries = 3
        for attempt in range(max_retries):
            try:
                await asyncio.wait_for(client.send_code_request(phone), timeout=30)
                break
            except FloodWaitError as e:
                if attempt == max_retries - 1:
                    await message.answer(
                        f"⏳ Rate limited by Telegram. Please wait {e.seconds} seconds and try again."
                    )
                    await client.disconnect()
                    await state.clear()
                    return
                await asyncio.sleep(min(e.seconds, 60))
            except asyncio.TimeoutError:
                if attempt == max_retries - 1:
                    await message.answer(
                        "⏰ Request timed out. Please try again later."
                    )
                    await client.disconnect()
                    await state.clear()
                    return
                await asyncio.sleep(5)
        
        await message.answer(
            f"📱 Confirmation code sent to {phone}\n\n"
            "Enter the code using the keyboard below:\n"
            "⏱️ Code expires in 5 minutes",
            reply_markup=get_digit_keyboard()
        )
        await state.set_state(AuthStates.waiting_code)
        await state.update_data(
            code_input="", 
            code_sent_time=datetime.now(),
            attempts=0
        )
        
        # Log successful code request
        await Database.log_user_activity(
            message.from_user.id, "code_requested", phone
        )
        
    except PhoneNumberInvalidError:
        await message.answer("❌ Invalid phone number!")
        await state.clear()
        logger.warning(f"Invalid phone number attempt: {phone}")
        
    except Exception as e:
        await message.answer(f"❌ Connection error: {str(e)}")
        if 'client' in locals() and client:
            try:
                await client.disconnect()
            except:
                pass
        await state.clear()
        logger.error(f"Auth error for {phone}: {e}")


@router.callback_query(AuthStates.waiting_code, lambda c: c.data.startswith("digit_"))
async def process_digit(callback: types.CallbackQuery, state: FSMContext):
    """Process digit input with code expiration check"""
    data = await state.get_data()
    
    # Check code expiration (5 minutes)
    code_sent_time = data.get("code_sent_time")
    if code_sent_time and datetime.now() - code_sent_time > timedelta(minutes=5):
        await callback.message.edit_text(
            "⏰ Code has expired. Please start over.",
            reply_markup=get_back_to_main_menu()
        )
        await state.clear()
        return
    
    digit = callback.data.split("_")[1]
    current_code = data.get("code_input", "")
    
    if digit == "clear":
        new_code = ""
    elif digit == "backspace":
        new_code = current_code[:-1]
    else:
        new_code = current_code + digit
        
        # Limit code length
        if len(new_code) > 6:
            await callback.answer("❌ Code too long!")
            return
    
    await state.update_data(code_input=new_code)
    
    # Show masked code with progress
    masked_code = "●" * len(new_code)
    remaining_time = 5 - int((datetime.now() - code_sent_time).total_seconds() / 60) if code_sent_time else 5
    
    await callback.message.edit_text(
        f"📱 Confirmation Code:\n\n"
        f"Entered code: {masked_code}\n"
        f"⏱️ Time remaining: ~{remaining_time} minutes\n\n"
        "When you enter the complete code, press ✅ Confirm",
        reply_markup=get_digit_keyboard(len(new_code) >= 4)
    )


@router.callback_query(AuthStates.waiting_code, lambda c: c.data == "confirm_code")
async def confirm_code(callback: types.CallbackQuery, state: FSMContext):
    """Confirm entered code with enhanced validation"""
    data = await state.get_data()
    code = data.get("code_input", "")
    phone = data.get("phone")
    client = data.get("client")
    proxy = data.get("proxy")
    attempts = data.get("attempts", 0)
    
    # Validate code length
    if len(code) < 4:
        await callback.answer("❌ Code too short!")
        return
    
    # Check attempt limit
    if attempts >= 3:
        await callback.message.edit_text(
            "❌ Too many failed attempts. Please start over.",
            reply_markup=get_back_to_main_menu()
        )
        await state.clear()
        return
    
    try:
        # Show processing message
        await callback.message.edit_text(
            "⏳ Verifying code...",
            reply_markup=None
        )
        
        # Authorize with timeout
        await asyncio.wait_for(client.sign_in(phone, code), timeout=30)
        
        # Generate realistic device info
        device_info = {
            "name": random.choice([
                "Samsung Galaxy S23", "iPhone 14", "Xiaomi Redmi Note 12",
                "OnePlus 11", "Google Pixel 7", "Huawei P50"
            ]),
            "os": random.choice([
                "Android 13", "iOS 16", "Android 12", "iOS 15"
            ]),
            "version": random.choice([
                "9.1.0", "9.0.2", "8.9.1", "8.8.3"
            ])
        }
        
        # Create secure session path
        session_filename = f"{phone.replace('+', '')}.session"
        if not SecurityValidator.is_safe_filename(session_filename):
            raise ValueError("Invalid session filename")
        
        session_path = os.path.join("sessions", session_filename)
        
        # Save to database with validation
        success = await Database.add_session(
            user_telegram_id=callback.from_user.id,
            phone_number=phone,
            session_file=session_path,
            device_info=device_info,
            proxy_info=proxy
        )
        
        if success:
            proxy_text = f"{proxy['host']}:{proxy['port']}" if proxy else "Not used"
            
            await callback.message.edit_text(
                f"✅ <b>Account successfully added!</b>\n\n"
                f"📱 Number: {phone}\n"
                f"📱 Device: {device_info['name']}\n"
                f"🔧 OS: {device_info['os']}\n"
                f"📦 Version: {device_info['version']}\n"
                f"🌐 Proxy: {proxy_text}\n\n"
                f"🔒 Session secured and encrypted",
                reply_markup=get_back_to_main_menu()
            )
            
            # Log successful addition
            await Database.log_user_activity(
                callback.from_user.id, "account_added", phone
            )
        else:
            await callback.message.edit_text(
                "❌ Database error! Please try again.",
                reply_markup=get_back_to_main_menu()
            )
        
        await client.disconnect()
        await state.clear()
        
    except SessionPasswordNeededError:
        await callback.message.edit_text(
            "🔐 Two-factor authentication is enabled for this account.\n"
            "Enter your cloud password:",
            reply_markup=get_back_to_main_menu()
        )
        await state.set_state(AuthStates.waiting_2fa)
        
    except PhoneCodeInvalidError:
        attempts += 1
        await state.update_data(attempts=attempts)
        
        remaining_attempts = 3 - attempts
        if remaining_attempts > 0:
            await callback.answer(f"❌ Invalid code! {remaining_attempts} attempts left")
            # Reset code input
            await state.update_data(code_input="")
            await callback.message.edit_text(
                f"📱 Confirmation Code:\n\n"
                f"❌ Invalid code entered\n"
                f"⚠️ {remaining_attempts} attempts remaining\n\n"
                "Please enter the correct code:",
                reply_markup=get_digit_keyboard()
            )
        else:
            await callback.message.edit_text(
                "❌ Too many invalid attempts. Please start over.",
                reply_markup=get_back_to_main_menu()
            )
            await state.clear()
        
    except asyncio.TimeoutError:
        await callback.message.edit_text(
            "⏰ Verification timed out. Please try again.",
            reply_markup=get_back_to_main_menu()
        )
        await state.clear()
        
    except Exception as e:
        logger.error(f"Auth error for {phone}: {e}")
        await callback.message.edit_text(
            f"❌ Authorization error: {str(e)}",
            reply_markup=get_back_to_main_menu()
        )
        await state.clear()


@router.message(AuthStates.waiting_2fa)
async def process_2fa(message: types.Message, state: FSMContext):
    """Process 2FA password with enhanced security"""
    password = InputValidator.sanitize_text(message.text.strip(), 100)
    data = await state.get_data()
    client = data.get("client")
    phone = data.get("phone")
    proxy = data.get("proxy")
    
    if not password:
        await message.answer("❌ Password cannot be empty!")
        return
    
    try:
        # Show processing
        processing_msg = await message.answer("⏳ Verifying password...")
        
        # Verify 2FA with timeout
        await asyncio.wait_for(client.sign_in(password=password), timeout=30)
        
        # Generate device info
        device_info = {
            "name": random.choice([
                "Samsung Galaxy S23", "iPhone 14", "Xiaomi Redmi Note 12"
            ]),
            "os": random.choice([
                "Android 13", "iOS 16", "Android 12"
            ]),
            "version": random.choice([
                "9.1.0", "9.0.2", "8.9.1"
            ])
        }
        
        session_filename = f"{phone.replace('+', '')}.session"
        session_path = os.path.join("sessions", session_filename)
        
        success = await Database.add_session(
            user_telegram_id=message.from_user.id,
            phone_number=phone,
            session_file=session_path,
            device_info=device_info,
            proxy_info=proxy
        )
        
        if success:
            proxy_text = f"{proxy['host']}:{proxy['port']}" if proxy else "Not used"
            
            await processing_msg.edit_text(
                f"✅ <b>Account successfully added!</b>\n\n"
                f"📱 Number: {phone}\n"
                f"📱 Device: {device_info['name']}\n"
                f"🔧 OS: {device_info['os']}\n"
                f"📦 Version: {device_info['version']}\n"
                f"🌐 Proxy: {proxy_text}\n\n"
                f"🔒 2FA account secured",
                reply_markup=get_back_to_main_menu()
            )
            
            await Database.log_user_activity(
                message.from_user.id, "2fa_account_added", phone
            )
        else:
            await processing_msg.edit_text(
                "❌ Database error! Please try again.",
                reply_markup=get_back_to_main_menu()
            )
        
        await client.disconnect()
        await state.clear()
        
    except asyncio.TimeoutError:
        await message.answer(
            "⏰ Password verification timed out. Please try again.",
            reply_markup=get_back_to_main_menu()
        )
        await state.clear()
        
    except Exception as e:
        logger.warning(f"2FA error for {phone}: {e}")
        await message.answer(f"❌ Invalid password or error: {str(e)}")


@router.callback_query(lambda c: c.data == "back_to_main")
async def back_to_main_menu(callback: types.CallbackQuery, state: FSMContext):
    """Return to main menu with cleanup"""
    # Clean up any active client connections
    data = await state.get_data()
    client = data.get("client")
    if client:
        try:
            await client.disconnect()
        except:
            pass
    
    await state.clear()
    
    from keyboards.inline import get_main_menu
    
    welcome_text = f"""
🤖 <b>Main Menu</b>

Hello, {callback.from_user.first_name}!

Choose an action:
"""
    
    await callback.message.edit_text(
        welcome_text,
        reply_markup=get_main_menu()
    )