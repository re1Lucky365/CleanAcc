from aiogram import Router, types
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database import Database
from keyboards.inline import get_main_menu, get_back_to_main_menu

router = Router()


@router.message(CommandStart())
async def start_command(message: types.Message, state: FSMContext):
    """Start command handler"""
    await state.clear()

    # Check if user is banned
    user = await Database.get_user(message.from_user.id)
    if user and user.get('is_banned'):
        await message.answer("❌ Your account has been suspended.")
        return

    # Add user to database
    await Database.add_user(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name
    )

    welcome_text = f"""
🤖 <b>Welcome to CleanAcc - Telegram Account Cleaner!</b>

Hello, {message.from_user.first_name}!

This bot will help you:
🔐 Authorize multiple Telegram accounts
🧹 Clean accounts from various data
📊 Manage sessions in personal cabinet

Choose an action from the menu below:
"""

    await message.answer(
        welcome_text,
        reply_markup=get_main_menu()
    )


@router.callback_query(lambda c: c.data == "quick_cleanup")
async def quick_cleanup_select_account(callback: types.CallbackQuery, state: FSMContext):
    """Quick account selection for cleanup"""
    sessions = await Database.get_user_sessions(callback.from_user.id)

    if not sessions:
        await callback.message.edit_text(
            "📱 <b>Select Account for Cleanup</b>\\n\\n"
            "You don't have any added accounts yet.\\n"
            "First add an account through the main menu.",
            reply_markup=get_back_to_main_menu()
        )
        return

    cleanup_text = """
🧹 <b>Select Account for Cleanup</b>

Choose the account you want to clean:
"""

    # Create keyboard with account list for cleanup
    keyboard = []
    for session in sessions:
        text = f"📞 {session['phone_number']} ({session.get('device_name', 'Unknown')})"
        keyboard.append([InlineKeyboardButton(
            text=text,
            callback_data=f"cleanup_session_{session['id']}"
        )])

    keyboard.append([InlineKeyboardButton(text="🔙 Back", callback_data="back_to_main")])

    await callback.message.edit_text(
        cleanup_text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard)
    )


@router.callback_query(lambda c: c.data == "back_to_main")
async def back_to_main_menu(callback: types.CallbackQuery, state: FSMContext):
    """Return to main menu"""
    await state.clear()

    start_text = """
👋 <b>Welcome to CleanAcc Bot!</b>

🧹 This bot will help you clean your Telegram accounts from:
• 💬 Personal chats
• 🤖 Bot chats  
• 👥 Groups and supergroups
• 📺 Channels
• 📞 Contacts

Choose an action:
"""

    await callback.message.edit_text(
        start_text,
        reply_markup=get_main_menu()
    )