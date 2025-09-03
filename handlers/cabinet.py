from aiogram import Router, types
from aiogram.fsm.context import FSMContext
import os

from database import Database
from keyboards.inline import get_cabinet_menu, get_sessions_list, get_session_actions, get_back_to_cabinet, get_back_to_main_menu
from states.states import CabinetStates

router = Router()


@router.callback_query(lambda c: c.data == "personal_cabinet")
async def personal_cabinet(callback: types.CallbackQuery, state: FSMContext):
    """Personal cabinet"""
    await state.clear()
    
    sessions = await Database.get_user_sessions(callback.from_user.id)
    
    cabinet_text = f"""
👤 <b>Personal Cabinet</b>

📊 Your statistics:
📱 Accounts: {len(sessions)}

Choose action:
"""
    
    await callback.message.edit_text(
        cabinet_text,
        reply_markup=get_cabinet_menu()
    )


@router.callback_query(lambda c: c.data == "view_accounts")
async def view_accounts(callback: types.CallbackQuery, state: FSMContext):
    """View accounts"""
    sessions = await Database.get_user_sessions(callback.from_user.id)
    
    if not sessions:
        await callback.message.edit_text(
            "📱 <b>Account List</b>\\n\\n"
            "You don't have any added accounts yet.\\n"
            "Use the \\\"➕ Add Account\\\" button in the main menu.",
            reply_markup=get_back_to_cabinet()
        )
        return
    
    accounts_text = "📱 <b>Your accounts:</b>\\n\\n"
    
    for i, session in enumerate(sessions, 1):
        proxy_info = "Used" if session.get('proxy_host') else "Not used"
        accounts_text += f"""
{i}. 📞 {session['phone_number']}
   📱 {session['device_name']}
   🔧 {session['device_os']}
   🌐 Proxy: {proxy_info}
   📅 Added: {session['created_at'][:16]}

"""
    
    await callback.message.edit_text(
        accounts_text,
        reply_markup=get_sessions_list(sessions)
    )


@router.callback_query(lambda c: c.data.startswith("session_"))
async def session_actions(callback: types.CallbackQuery, state: FSMContext):
    """Session actions"""
    session_id = int(callback.data.split("_")[1])
    session = await Database.get_session_by_id(session_id)
    
    if not session:
        await callback.answer("❌ Session not found!")
        return
    
    proxy_info = f"{session['proxy_host']}:{session['proxy_port']}" if session.get('proxy_host') else "Not used"
    
    session_text = f"""
📱 <b>Account Management</b>

📞 Number: {session['phone_number']}
📱 Device: {session['device_name']}
🔧 OS: {session['device_os']}
📦 App version: {session['app_version']}
🌐 Proxy: {proxy_info}
📅 Added: {session['created_at'][:16]}

Choose action:
"""
    
    await callback.message.edit_text(
        session_text,
        reply_markup=get_session_actions(session_id)
    )


@router.callback_query(lambda c: c.data.startswith("delete_session_"))
async def delete_session_confirm(callback: types.CallbackQuery, state: FSMContext):
    """Session deletion confirmation"""
    session_id = int(callback.data.split("_")[2])
    session = await Database.get_session_by_id(session_id)
    
    if not session:
        await callback.answer("❌ Session not found!")
        return
    
    confirm_text = f"""
⚠️ <b>Deletion Confirmation</b>

Do you really want to delete the account?

📞 Number: {session['phone_number']}
📱 Device: {session['device_name']}

❗️ This action cannot be undone!
"""
    
    from keyboards.inline import get_delete_confirmation
    
    await callback.message.edit_text(
        confirm_text,
        reply_markup=get_delete_confirmation(session_id)
    )


@router.callback_query(lambda c: c.data.startswith("confirm_delete_"))
async def confirm_delete_session(callback: types.CallbackQuery, state: FSMContext):
    """Final session deletion"""
    session_id = int(callback.data.split("_")[2])
    session = await Database.get_session_by_id(session_id)
    
    if not session:
        await callback.answer("❌ Session not found!")
        return
    
    # Delete session file
    try:
        if os.path.exists(session['session_file']):
            os.remove(session['session_file'])
    except Exception as e:
        print(f"Session file deletion error: {e}")
    
    # Delete from database
    success = await Database.delete_session(session_id, callback.from_user.id)
    
    if success:
        await callback.message.edit_text(
            f"✅ Account {session['phone_number']} successfully deleted!",
            reply_markup=get_back_to_cabinet()
        )
    else:
        await callback.message.edit_text(
            "❌ Account deletion error!",
            reply_markup=get_back_to_cabinet()
        )


@router.callback_query(lambda c: c.data.startswith("cleanup_session_"))
async def cleanup_session(callback: types.CallbackQuery, state: FSMContext):
    """Go to account cleanup"""
    session_id = int(callback.data.split("_")[2])
    
    await state.update_data(selected_session_id=session_id)
    
    from handlers.cleanup import show_cleanup_menu
    await show_cleanup_menu(callback, state)


@router.callback_query(lambda c: c.data == "back_to_cabinet")
async def back_to_cabinet(callback: types.CallbackQuery, state: FSMContext):
    """Return to personal cabinet"""
    await personal_cabinet(callback, state)