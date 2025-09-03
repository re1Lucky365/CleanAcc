from aiogram import Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

import config
from database import Database
from keyboards.inline import get_admin_menu, get_user_management_menu, get_back_to_admin
from states.states import AdminStates

router = Router()


def is_admin(user_id: int) -> bool:
    """Проверка, является ли пользователь администратором"""
    return user_id in config.ADMIN_IDS


@router.message(Command("admin"))
async def admin_panel(message: types.Message, state: FSMContext):
    """Админ-панель"""
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели!")
        return
    
    await state.clear()
    
    stats = await Database.get_stats()
    
    admin_text = f"""
🔧 <b>Админ-панель</b>

📊 <b>Статистика:</b>
👥 Пользователей: {stats['users_count']}
📱 Сессий: {stats['sessions_count']}
🚫 Забаненных: {stats['banned_count']}

Выберите действие:
"""
    
    await message.answer(
        admin_text,
        reply_markup=get_admin_menu()
    )


@router.callback_query(lambda c: c.data == "admin_stats")
async def admin_stats(callback: types.CallbackQuery, state: FSMContext):
    """Подробная статистика"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа!")
        return
    
    stats = await Database.get_stats()
    
    # Получаем информацию о прокси
    from main import global_proxy_manager
    proxy_count = await global_proxy_manager.get_proxy_count() if global_proxy_manager else 0
    proxy_url = await Database.get_proxy_url()
    
    stats_text = f"""
📊 <b>Подробная статистика</b>

👥 <b>Пользователи:</b>
• Всего: {stats['users_count']}
• Забанено: {stats['banned_count']}
• Активных: {stats['users_count'] - stats['banned_count']}

📱 <b>Сессии:</b>
• Всего аккаунтов: {stats['sessions_count']}

🌐 <b>Прокси:</b>
• Загружено: {proxy_count}
• URL источник: {proxy_url or 'Не настроен'}

🤖 <b>Бот:</b>
• Статус: ✅ Работает
• Версия: 1.0.0
"""
    
    await callback.message.edit_text(
        stats_text,
        reply_markup=get_back_to_admin()
    )


@router.callback_query(lambda c: c.data == "manage_users")
async def manage_users(callback: types.CallbackQuery, state: FSMContext):
    """Управление пользователями"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа!")
        return
    
    users = await Database.get_all_users()
    
    users_text = "👥 <b>Управление пользователями</b>\n\n"
    
    if not users:
        users_text += "Пользователей пока нет."
    else:
        for user in users[:10]:  # Показываем первых 10
            status = "🚫 Забанен" if user.get('is_banned') else "✅ Активен"
            username = f"@{user['username']}" if user.get('username') else "Без username"
            users_text += f"""
👤 {user['first_name']} ({username})
   ID: {user['telegram_id']}
   Статус: {status}
   Дата регистрации: {user['created_at'][:16]}

"""
    
    await callback.message.edit_text(
        users_text,
        reply_markup=get_user_management_menu()
    )


@router.callback_query(lambda c: c.data == "ban_user")
async def ban_user_start(callback: types.CallbackQuery, state: FSMContext):
    """Начать процесс бана пользователя"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа!")
        return
    
    await callback.message.edit_text(
        "🚫 <b>Бан пользователя</b>\n\n"
        "Введите Telegram ID пользователя для бана:",
        reply_markup=get_back_to_admin()
    )
    
    await state.set_state(AdminStates.waiting_ban_user_id)


@router.message(AdminStates.waiting_ban_user_id)
async def process_ban_user(message: types.Message, state: FSMContext):
    """Обработка бана пользователя"""
    try:
        user_id = int(message.text.strip())
        
        # Проверяем, что это не администратор
        if user_id in config.ADMIN_IDS:
            await message.answer("❌ Нельзя забанить администратора!")
            return
        
        # Проверяем, существует ли пользователь
        user = await Database.get_user(user_id)
        if not user:
            await message.answer("❌ Пользователь не найден!")
            return
        
        # Баним пользователя
        success = await Database.ban_user(user_id)
        
        if success:
            await message.answer(
                f"✅ Пользователь {user['first_name']} (ID: {user_id}) забанен!",
                reply_markup=get_back_to_admin()
            )
        else:
            await message.answer(
                "❌ Ошибка при бане пользователя!",
                reply_markup=get_back_to_admin()
            )
        
        await state.clear()
        
    except ValueError:
        await message.answer("❌ Введите корректный числовой ID!")


@router.callback_query(lambda c: c.data == "unban_user")
async def unban_user_start(callback: types.CallbackQuery, state: FSMContext):
    """Начать процесс разбана пользователя"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа!")
        return
    
    await callback.message.edit_text(
        "✅ <b>Разбан пользователя</b>\n\n"
        "Введите Telegram ID пользователя для разбана:",
        reply_markup=get_back_to_admin()
    )
    
    await state.set_state(AdminStates.waiting_unban_user_id)


@router.message(AdminStates.waiting_unban_user_id)
async def process_unban_user(message: types.Message, state: FSMContext):
    """Обработка разбана пользователя"""
    try:
        user_id = int(message.text.strip())
        
        # Проверяем, существует ли пользователь
        user = await Database.get_user(user_id)
        if not user:
            await message.answer("❌ Пользователь не найден!")
            return
        
        # Разбаниваем пользователя
        success = await Database.unban_user(user_id)
        
        if success:
            await message.answer(
                f"✅ Пользователь {user['first_name']} (ID: {user_id}) разбанен!",
                reply_markup=get_back_to_admin()
            )
        else:
            await message.answer(
                "❌ Ошибка при разбане пользователя!",
                reply_markup=get_back_to_admin()
            )
        
        await state.clear()
        
    except ValueError:
        await message.answer("❌ Введите корректный числовой ID!")


@router.callback_query(lambda c: c.data == "proxy_settings")
async def proxy_settings(callback: types.CallbackQuery, state: FSMContext):
    """Настройки прокси"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа!")
        return
    
    proxy_url = await Database.get_proxy_url()
    from main import global_proxy_manager
    proxy_count = await global_proxy_manager.get_proxy_count() if global_proxy_manager else 0
    
    proxy_text = f"""
🌐 <b>Настройки прокси</b>

📋 <b>Текущие настройки:</b>
• URL: {proxy_url or 'Не установлен'}
• Загружено прокси: {proxy_count}
• Обновление: каждые 30 минут

Введите новый URL для обновления списка прокси:
"""
    
    await callback.message.edit_text(
        proxy_text,
        reply_markup=get_back_to_admin()
    )
    
    await state.set_state(AdminStates.waiting_proxy_url)


@router.message(AdminStates.waiting_proxy_url)
async def process_proxy_url(message: types.Message, state: FSMContext):
    """Обработка нового URL прокси"""
    url = message.text.strip()
    
    # Базовая проверка URL
    if not url.startswith(('http://', 'https://')):
        await message.answer("❌ Введите корректный URL (должен начинаться с http:// или https://)")
        return
    
    # Сохраняем URL
    success = await Database.set_proxy_url(url)
    
    if success:
        # Обновляем прокси
        from main import global_proxy_manager
        if global_proxy_manager:
            await global_proxy_manager.update_proxy_list()
            proxy_count = await global_proxy_manager.get_proxy_count()
        else:
            proxy_count = 0
        
        await message.answer(
            f"✅ URL прокси обновлен!\n\n"
            f"🌐 Новый URL: {url}\n"
            f"📊 Загружено прокси: {proxy_count}",
            reply_markup=get_back_to_admin()
        )
    else:
        await message.answer(
            "❌ Ошибка сохранения URL!",
            reply_markup=get_back_to_admin()
        )
    
    await state.clear()


@router.callback_query(lambda c: c.data == "broadcast")
async def broadcast_start(callback: types.CallbackQuery, state: FSMContext):
    """Начать рассылку"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа!")
        return
    
    await callback.message.edit_text(
        "📢 <b>Рассылка сообщений</b>\n\n"
        "Введите текст сообщения для рассылки всем пользователям:",
        reply_markup=get_back_to_admin()
    )
    
    await state.set_state(AdminStates.waiting_broadcast_text)


@router.message(AdminStates.waiting_broadcast_text)
async def process_broadcast(message: types.Message, state: FSMContext):
    """Обработка рассылки"""
    broadcast_text = message.text
    
    users = await Database.get_all_users()
    active_users = [user for user in users if not user.get('is_banned')]
    
    if not active_users:
        await message.answer("❌ Нет активных пользователей для рассылки!")
        await state.clear()
        return
    
    await message.answer(
        f"🚀 Начинаю рассылку для {len(active_users)} пользователей..."
    )
    
    success_count = 0
    error_count = 0
    
    for user in active_users:
        try:
            await message.bot.send_message(
                chat_id=user['telegram_id'],
                text=f"📢 <b>Сообщение от администрации:</b>\n\n{broadcast_text}"
            )
            success_count += 1
        except Exception as e:
            error_count += 1
            print(f"Ошибка отправки пользователю {user['telegram_id']}: {e}")
    
    result_text = f"""
✅ <b>Рассылка завершена!</b>

📊 <b>Результаты:</b>
• Успешно отправлено: {success_count}
• Ошибок: {error_count}
• Всего попыток: {len(active_users)}
"""
    
    await message.answer(
        result_text,
        reply_markup=get_back_to_admin()
    )
    
    await state.clear()


@router.callback_query(lambda c: c.data == "back_to_admin")
async def back_to_admin(callback: types.CallbackQuery, state: FSMContext):
    """Возврат в админ-панель"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа!")
        return
    
    await state.clear()
    
    stats = await Database.get_stats()
    
    admin_text = f"""
🔧 <b>Админ-панель</b>

📊 <b>Статистика:</b>
👥 Пользователей: {stats['users_count']}
📱 Сессий: {stats['sessions_count']}
🚫 Забаненных: {stats['banned_count']}

Выберите действие:
"""
    
    await callback.message.edit_text(
        admin_text,
        reply_markup=get_admin_menu()
    )
