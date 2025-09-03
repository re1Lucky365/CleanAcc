from aiogram.types import ReplyKeyboardMarkup, KeyboardButton


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    """Keyboard with cancel button"""
    keyboard = [
        [KeyboardButton(text="❌ Cancel")]
    ]
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        one_time_keyboard=True
    )


def get_remove_keyboard() -> ReplyKeyboardMarkup:
    """Remove keyboard"""
    return ReplyKeyboardMarkup(
        keyboard=[],
        resize_keyboard=True
    )