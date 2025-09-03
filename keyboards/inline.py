from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from typing import List, Dict, Any


def get_main_menu() -> InlineKeyboardMarkup:
    """Main menu"""
    keyboard = [
        [InlineKeyboardButton(text="➕ Add Account", callback_data="add_account")],
        [InlineKeyboardButton(text="👤 Personal Cabinet", callback_data="personal_cabinet")],
        [InlineKeyboardButton(text="🧹 Clean Account", callback_data="quick_cleanup")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_auth_menu() -> InlineKeyboardMarkup:
    """Authorization menu"""
    keyboard = [
        [InlineKeyboardButton(text="🔙 Back", callback_data="back_to_main")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_digit_keyboard(show_confirm: bool = False) -> InlineKeyboardMarkup:
    """Digital keyboard for code input"""
    keyboard = [
        [
            InlineKeyboardButton(text="1", callback_data="digit_1"),
            InlineKeyboardButton(text="2", callback_data="digit_2"),
            InlineKeyboardButton(text="3", callback_data="digit_3")
        ],
        [
            InlineKeyboardButton(text="4", callback_data="digit_4"),
            InlineKeyboardButton(text="5", callback_data="digit_5"),
            InlineKeyboardButton(text="6", callback_data="digit_6")
        ],
        [
            InlineKeyboardButton(text="7", callback_data="digit_7"),
            InlineKeyboardButton(text="8", callback_data="digit_8"),
            InlineKeyboardButton(text="9", callback_data="digit_9")
        ],
        [
            InlineKeyboardButton(text="🔄 Clear", callback_data="digit_clear"),
            InlineKeyboardButton(text="0", callback_data="digit_0"),
            InlineKeyboardButton(text="⬅️ Delete", callback_data="digit_backspace")
        ]
    ]

    if show_confirm:
        keyboard.append([InlineKeyboardButton(text="✅ Confirm", callback_data="confirm_code")])

    keyboard.append([InlineKeyboardButton(text="🔙 Back", callback_data="back_to_main")])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_back_to_main_menu() -> InlineKeyboardMarkup:
    """Back to main menu button"""
    keyboard = [[InlineKeyboardButton(text="🔙 Back to Main Menu", callback_data="back_to_main")]]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_cabinet_menu() -> InlineKeyboardMarkup:
    """Personal cabinet menu"""
    keyboard = [
        [InlineKeyboardButton(text="📱 My Accounts", callback_data="view_accounts")],
        [InlineKeyboardButton(text="➕ Add Account", callback_data="add_account")],
        [InlineKeyboardButton(text="🔙 Main Menu", callback_data="back_to_main")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_sessions_list(sessions: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    """Sessions list"""
    keyboard = []

    for session in sessions:
        text = f"📞 {session['phone_number']} - {session['device_name']}"
        keyboard.append([InlineKeyboardButton(
            text=text, 
            callback_data=f"session_{session['id']}"
        )])

    keyboard.append([InlineKeyboardButton(text="🔙 Back", callback_data="back_to_cabinet")])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_session_actions(session_id: int) -> InlineKeyboardMarkup:
    """Session actions"""
    keyboard = [
        [InlineKeyboardButton(text="🧹 Clean Account", callback_data=f"cleanup_session_{session_id}")],
        [InlineKeyboardButton(text="🗑 Delete Session", callback_data=f"delete_session_{session_id}")],
        [InlineKeyboardButton(text="🔙 Back", callback_data="view_accounts")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_delete_confirmation(session_id: int) -> InlineKeyboardMarkup:
    """Session deletion confirmation"""
    keyboard = [
        [
            InlineKeyboardButton(text="✅ Yes, delete", callback_data=f"confirm_delete_{session_id}"),
            InlineKeyboardButton(text="❌ Cancel", callback_data=f"session_{session_id}")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_back_to_cabinet() -> InlineKeyboardMarkup:
    """Back to cabinet button"""
    keyboard = [[InlineKeyboardButton(text="🔙 Back to Cabinet", callback_data="back_to_cabinet")]]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_cleanup_menu(cleanup_settings: Dict[str, bool]) -> InlineKeyboardMarkup:
    """Cleanup options selection menu"""

    def get_status_icon(enabled: bool) -> str:
        return "✅" if enabled else "❌"

    keyboard = [
        [InlineKeyboardButton(
            text=f"{get_status_icon(cleanup_settings.get('personal_chats', False))} Personal chats", 
            callback_data="toggle_personal_chats"
        )],
        [InlineKeyboardButton(
            text=f"{get_status_icon(cleanup_settings.get('bot_chats', False))} Bot chats", 
            callback_data="toggle_bot_chats"
        )],
        [InlineKeyboardButton(
            text=f"{get_status_icon(cleanup_settings.get('groups', False))} Groups", 
            callback_data="toggle_groups"
        )],
        [InlineKeyboardButton(
            text=f"{get_status_icon(cleanup_settings.get('channels', False))} Channels", 
            callback_data="toggle_channels"
        )],
        [InlineKeyboardButton(
            text=f"{get_status_icon(cleanup_settings.get('contacts', False))} Contacts", 
            callback_data="toggle_contacts"
        )],
        [InlineKeyboardButton(
            text=f"{get_status_icon(cleanup_settings.get('telegram_chat', False))} Telegram chat", 
            callback_data="toggle_telegram_chat"
        )],
        [InlineKeyboardButton(
            text=f"{get_status_icon(cleanup_settings.get('spambot_chat', False))} Spambot chat", 
            callback_data="toggle_spambot_chat"
        )],
        [InlineKeyboardButton(text="🚀 Start Cleanup", callback_data="start_cleanup")],
        [InlineKeyboardButton(text="🔙 Back", callback_data="back_to_cabinet")]
    ]

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_cleanup_confirmation() -> InlineKeyboardMarkup:
    """Cleanup confirmation"""
    keyboard = [
        [
            InlineKeyboardButton(text="✅ Yes, clean", callback_data="confirm_cleanup"),
            InlineKeyboardButton(text="❌ Cancel", callback_data="cancel_cleanup")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_admin_menu() -> InlineKeyboardMarkup:
    """Admin panel"""
    keyboard = [
        [InlineKeyboardButton(text="📊 Statistics", callback_data="admin_stats")],
        [InlineKeyboardButton(text="👥 User Management", callback_data="manage_users")],
        [InlineKeyboardButton(text="🌐 Proxy Settings", callback_data="proxy_settings")],
        [InlineKeyboardButton(text="📢 Broadcast", callback_data="broadcast")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_user_management_menu() -> InlineKeyboardMarkup:
    """User management menu"""
    keyboard = [
        [InlineKeyboardButton(text="🚫 Ban User", callback_data="ban_user")],
        [InlineKeyboardButton(text="✅ Unban User", callback_data="unban_user")],
        [InlineKeyboardButton(text="🔙 Back", callback_data="back_to_admin")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_back_to_admin() -> InlineKeyboardMarkup:
    """Return to admin panel"""
    keyboard = [
        [InlineKeyboardButton(text="🔙 Admin Panel", callback_data="back_to_admin")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)