from aiogram.fsm.state import State, StatesGroup


class AuthStates(StatesGroup):
    """States for authorization process"""
    waiting_phone = State()
    waiting_code = State()
    waiting_2fa = State()


class CabinetStates(StatesGroup):
    """States for personal cabinet"""
    viewing_accounts = State()
    managing_session = State()


class CleanupStates(StatesGroup):
    """States for cleanup process"""
    selecting_session = State()
    selecting_options = State()
    confirming = State()
    processing = State()


class AdminStates(StatesGroup):
    """States for admin panel"""
    waiting_ban_user_id = State()
    waiting_unban_user_id = State()
    waiting_proxy_url = State()
    waiting_broadcast_text = State()
