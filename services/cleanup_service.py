"""
Enhanced Cleanup Service for CleanAcc Bot
Repository: https://github.com/MeherMankar/CleanAcc
Developer: @MeherMankar
"""

import asyncio
import logging
from typing import Dict, Any, Callable, Optional, List, Tuple
from telethon import TelegramClient
from telethon.tl.types import User, Chat, Channel
from telethon.tl.functions.messages import DeleteHistoryRequest
from telethon.tl.functions.channels import LeaveChannelRequest
from telethon.tl.functions.messages import DeleteChatUserRequest
from telethon.tl.functions.contacts import DeleteContactsRequest, GetContactsRequest
from telethon.errors import ChatAdminRequiredError, UserNotParticipantError, ChatIdInvalidError, FloodWaitError
from datetime import datetime
import json

from services.telegram_client import TelegramClientService
from database import Database
import config

logger = logging.getLogger(__name__)

class CleanupProgress:
    """Track cleanup progress with detailed metrics"""
    
    def __init__(self, history_id: int):
        self.history_id = history_id
        self.total_items = 0
        self.processed_items = 0
        self.deleted_items = 0
        self.errors = []
        self.start_time = datetime.now()
        self.current_operation = ""
    
    async def update_progress(self, operation: str, processed: int = None, deleted: int = None):
        """Update progress and sync to database"""
        self.current_operation = operation
        if processed is not None:
            self.processed_items = processed
        if deleted is not None:
            self.deleted_items = deleted
        
        await Database.update_cleanup_progress(
            self.history_id, self.processed_items, self.deleted_items
        )
    
    def add_error(self, error: str):
        """Add error to tracking"""
        self.errors.append(f"{datetime.now().isoformat()}: {error}")
        logger.warning(f"Cleanup error: {error}")
    
    def get_progress_text(self) -> str:
        """Get formatted progress text"""
        elapsed = (datetime.now() - self.start_time).total_seconds()
        rate = self.processed_items / elapsed if elapsed > 0 else 0
        
        return f"""
🔄 {self.current_operation}
📊 Progress: {self.processed_items}/{self.total_items}
✅ Deleted: {self.deleted_items}
⚡ Rate: {rate:.1f} items/sec
⏱️ Elapsed: {int(elapsed)}s
"""

class EnhancedCleanupService:
    """Enhanced cleanup service with progress tracking and error recovery"""

    def __init__(self):
        self.client_service = TelegramClientService()

    async def cleanup_account(self, session_data: Dict[str, Any],
                            cleanup_settings: Dict[str, bool],
                            progress_callback: Optional[Callable] = None) -> str:
        """
        Perform account cleanup with enhanced tracking and error recovery
        """
        client = await self.client_service.get_client_from_session(session_data)
        
        # Start cleanup history tracking
        cleanup_types = [k for k, v in cleanup_settings.items() if v]
        history_id = await Database.start_cleanup_history(
            session_data['id'], 
            session_data.get('user_telegram_id', 0),
            json.dumps(cleanup_types)
        )
        
        if not history_id:
            return "❌ Failed to initialize cleanup tracking"
        
        progress = CleanupProgress(history_id)
        results = []

        try:
            await client.connect()

            if not await client.is_user_authorized():
                await Database.complete_cleanup_history(history_id, "failed", "Session invalid")
                return "❌ Session is invalid, re-authorization required"

            if progress_callback:
                await progress_callback("✅ Connection established\n⏳ Analyzing account...")

            # Get all dialogs with progress tracking
            dialogs = []
            dialog_count = 0
            async for dialog in client.iter_dialogs():
                dialogs.append(dialog)
                dialog_count += 1
                if dialog_count % 10 == 0 and progress_callback:
                    await progress_callback(f"📋 Found {dialog_count} dialogs...")

            progress.total_items = len(dialogs)
            await progress.update_progress(f"Found {len(dialogs)} dialogs", 0, 0)

            if progress_callback:
                await progress_callback(progress.get_progress_text())

            # Execute cleanup operations with progress tracking
            if cleanup_settings.get('personal_chats', False):
                count = await self._cleanup_personal_chats_enhanced(
                    client, dialogs, progress, progress_callback
                )
                results.append(f"💬 Deleted personal chats: {count}")

            if cleanup_settings.get('bot_chats', False):
                count = await self._cleanup_bot_chats_enhanced(
                    client, dialogs, progress, progress_callback
                )
                results.append(f"🤖 Deleted bot chats: {count}")

            if cleanup_settings.get('groups', False):
                count = await self._leave_groups_enhanced(
                    client, dialogs, progress, progress_callback
                )
                results.append(f"👥 Left groups: {count}")

            if cleanup_settings.get('channels', False):
                count = await self._leave_channels_enhanced(
                    client, dialogs, progress, progress_callback
                )
                results.append(f"📺 Unsubscribed from channels: {count}")

            if cleanup_settings.get('contacts', False):
                count = await self._cleanup_contacts_enhanced(
                    client, progress, progress_callback
                )
                results.append(f"📞 Deleted contacts: {count}")

            if cleanup_settings.get('telegram_chat', False):
                count = await self._cleanup_telegram_chat_enhanced(
                    client, dialogs, progress, progress_callback
                )
                results.append(f"📢 Cleaned Telegram dialog: {'✅' if count > 0 else '❌'}")

            if cleanup_settings.get('spambot_chat', False):
                count = await self._cleanup_spambot_chat_enhanced(
                    client, dialogs, progress, progress_callback
                )
                results.append(f"🚫 Spambot cleanup: {count}")

            # Final verification
            if progress_callback:
                await progress_callback("🔍 Final verification...")
            
            remaining_count = await self._final_cleanup_check_enhanced(
                client, cleanup_settings, progress, progress_callback
            )
            if remaining_count > 0:
                results.append(f"🧹 Additionally cleaned: {remaining_count}")

            # Complete successfully
            await Database.complete_cleanup_history(history_id, "completed")
            
            final_result = "\n".join(results) if results else "✅ Cleanup completed"
            
            # Add summary statistics
            summary = f"""
📊 Cleanup Summary:
{final_result}

⏱️ Total time: {int((datetime.now() - progress.start_time).total_seconds())}s
📈 Items processed: {progress.processed_items}
✅ Items deleted: {progress.deleted_items}
⚠️ Errors: {len(progress.errors)}
"""
            return summary

        except FloodWaitError as e:
            error_msg = f"Rate limited by Telegram: wait {e.seconds} seconds"
            progress.add_error(error_msg)
            await Database.complete_cleanup_history(history_id, "rate_limited", error_msg)
            return f"⏳ {error_msg}"
            
        except Exception as e:
            error_msg = f"Cleanup error: {str(e)}"
            progress.add_error(error_msg)
            await Database.complete_cleanup_history(history_id, "failed", error_msg)
            return f"❌ {error_msg}"

        finally:
            try:
                await client.disconnect()
            except:
                pass

    async def _cleanup_personal_chats_enhanced(self, client, all_dialogs, progress: CleanupProgress, progress_callback=None):
        """Enhanced personal chats cleanup with progress tracking"""
        personal_dialogs = [
            dialog for dialog in all_dialogs
            if dialog.is_user and not dialog.entity.bot
        ]

        await progress.update_progress(f"Cleaning {len(personal_dialogs)} personal chats")
        
        if progress_callback:
            await progress_callback(progress.get_progress_text())

        count = 0
        for i, dialog in enumerate(personal_dialogs):
            success = await self._delete_dialog_with_retry(client, dialog, progress)
            if success:
                count += 1
            
            await progress.update_progress(
                f"Personal chats: {i+1}/{len(personal_dialogs)}", 
                i + 1, count
            )
            
            if progress_callback and (i + 1) % 5 == 0:
                await progress_callback(progress.get_progress_text())
            
            await asyncio.sleep(config.CLEANUP_DELAY_SECONDS)

        return count

    async def _cleanup_bot_chats_enhanced(self, client, all_dialogs, progress: CleanupProgress, progress_callback=None):
        """Enhanced bot chats cleanup"""
        bot_dialogs = [
            dialog for dialog in all_dialogs
            if dialog.is_user and dialog.entity.bot
        ]

        await progress.update_progress(f"Cleaning {len(bot_dialogs)} bot chats")
        
        count = 0
        for i, dialog in enumerate(bot_dialogs):
            success = await self._delete_dialog_with_retry(client, dialog, progress)
            if success:
                count += 1
            
            await progress.update_progress(
                f"Bot chats: {i+1}/{len(bot_dialogs)}", 
                progress.processed_items + i + 1, 
                progress.deleted_items + count
            )
            
            if progress_callback and (i + 1) % 5 == 0:
                await progress_callback(progress.get_progress_text())
            
            await asyncio.sleep(config.CLEANUP_DELAY_SECONDS)

        return count

    async def _leave_groups_enhanced(self, client: TelegramClient, dialogs, progress: CleanupProgress, progress_callback=None) -> int:
        """Enhanced group leaving with progress tracking"""
        group_dialogs = [d for d in dialogs if isinstance(d.entity, Chat)]
        supergroup_dialogs = [d for d in dialogs if isinstance(d.entity, Channel) and d.entity.megagroup]
        all_groups = group_dialogs + supergroup_dialogs

        await progress.update_progress(f"Leaving {len(all_groups)} groups")

        count = 0
        for i, dialog in enumerate(all_groups):
            try:
                if isinstance(dialog.entity, Chat):
                    await client(DeleteChatUserRequest(
                        chat_id=dialog.entity.id,
                        user_id='me'
                    ))
                else:
                    await client(LeaveChannelRequest(dialog.entity))
                
                count += 1
                
            except (ChatAdminRequiredError, UserNotParticipantError, ChatIdInvalidError):
                pass  # Already left or no permissions
            except FloodWaitError as e:
                progress.add_error(f"Rate limited leaving group {dialog.name}: wait {e.seconds}s")
                await asyncio.sleep(e.seconds)
                continue
            except Exception as e:
                progress.add_error(f"Error leaving group {dialog.name}: {e}")
                continue
            
            await progress.update_progress(
                f"Groups: {i+1}/{len(all_groups)}", 
                progress.processed_items + i + 1, 
                progress.deleted_items + count
            )
            
            if progress_callback and (i + 1) % 3 == 0:
                await progress_callback(progress.get_progress_text())
            
            await asyncio.sleep(config.CLEANUP_DELAY_SECONDS)

        return count

    async def _leave_channels_enhanced(self, client: TelegramClient, dialogs, progress: CleanupProgress, progress_callback=None) -> int:
        """Enhanced channel unsubscribing"""
        channel_dialogs = [d for d in dialogs if isinstance(d.entity, Channel) and not d.entity.megagroup]

        await progress.update_progress(f"Unsubscribing from {len(channel_dialogs)} channels")

        count = 0
        for i, dialog in enumerate(channel_dialogs):
            try:
                await client(LeaveChannelRequest(dialog.entity))
                count += 1
                
            except (UserNotParticipantError, ChatIdInvalidError):
                pass  # Already unsubscribed
            except FloodWaitError as e:
                progress.add_error(f"Rate limited leaving channel {dialog.name}: wait {e.seconds}s")
                await asyncio.sleep(e.seconds)
                continue
            except Exception as e:
                progress.add_error(f"Error leaving channel {dialog.name}: {e}")
                continue
            
            await progress.update_progress(
                f"Channels: {i+1}/{len(channel_dialogs)}", 
                progress.processed_items + i + 1, 
                progress.deleted_items + count
            )
            
            if progress_callback and (i + 1) % 3 == 0:
                await progress_callback(progress.get_progress_text())
            
            await asyncio.sleep(config.CLEANUP_DELAY_SECONDS)

        return count

    async def _cleanup_contacts_enhanced(self, client: TelegramClient, progress: CleanupProgress, progress_callback=None) -> int:
        """Enhanced contacts cleanup with batching"""
        try:
            await progress.update_progress("Getting contacts list")
            
            if progress_callback:
                await progress_callback(progress.get_progress_text())

            from telethon.tl.functions.contacts import GetContactsRequest
            result = await client(GetContactsRequest(hash=0))

            if not hasattr(result, 'contacts') or not result.contacts:
                return 0

            contacts = result.contacts
            await progress.update_progress(f"Deleting {len(contacts)} contacts")

            # Delete contacts in smaller batches with progress tracking
            contact_ids = [contact.user_id for contact in contacts]
            batch_size = config.MAX_CLEANUP_BATCH_SIZE
            deleted_count = 0

            for i in range(0, len(contact_ids), batch_size):
                batch = contact_ids[i:i + batch_size]
                try:
                    await client(DeleteContactsRequest(id=batch))
                    deleted_count += len(batch)
                    
                    await progress.update_progress(
                        f"Contacts: {min(i + batch_size, len(contact_ids))}/{len(contact_ids)}", 
                        progress.processed_items + min(i + batch_size, len(contact_ids)), 
                        progress.deleted_items + deleted_count
                    )
                    
                    if progress_callback:
                        await progress_callback(progress.get_progress_text())
                    
                    await asyncio.sleep(config.CLEANUP_DELAY_SECONDS * 2)  # Longer delay for contacts
                    
                except FloodWaitError as e:
                    progress.add_error(f"Rate limited deleting contacts: wait {e.seconds}s")
                    await asyncio.sleep(e.seconds)
                    continue
                except Exception as e:
                    progress.add_error(f"Error deleting contact batch: {e}")
                    continue

            return deleted_count

        except Exception as e:
            progress.add_error(f"Error cleaning contacts: {e}")
            return 0

    async def _cleanup_telegram_chat_enhanced(self, client: TelegramClient, dialogs, progress: CleanupProgress, progress_callback=None) -> int:
        """Enhanced Telegram official chat cleanup"""
        await progress.update_progress("Looking for Telegram dialogs")

        telegram_usernames = ['telegram', 'botfather', 'botfather_beta']
        telegram_names = ['Telegram', 'BotFather']

        count = 0
        for dialog in dialogs:
            if isinstance(dialog.entity, User):
                username = (getattr(dialog.entity, 'username', None) or '').lower()
                first_name = (getattr(dialog.entity, 'first_name', None) or '').lower()

                is_telegram = (
                    username in telegram_usernames or
                    any(name.lower() in first_name for name in telegram_names) or
                    'telegram' in username or
                    'telegram' in first_name
                )

                if is_telegram:
                    success = await self._delete_dialog_with_retry(client, dialog, progress)
                    if success:
                        count += 1

        return count

    async def _cleanup_spambot_chat_enhanced(self, client, all_dialogs, progress: CleanupProgress, progress_callback=None):
        """Enhanced Spambot dialog cleanup"""
        count = 0

        for dialog in all_dialogs:
            try:
                if (dialog.is_user and
                    dialog.entity.username and
                    (dialog.entity.username or '').lower() == 'spambot'):

                    success = await self._delete_dialog_with_retry(client, dialog, progress)
                    if success:
                        count += 1
                        break

            except Exception as e:
                progress.add_error(f"Error deleting Spambot dialog: {e}")
                continue

        return count

    async def _final_cleanup_check_enhanced(self, client, cleanup_settings, progress: CleanupProgress, progress_callback=None):
        """Enhanced final cleanup check"""
        count = 0

        try:
            await progress.update_progress("Final verification of remaining dialogs")
            
            remaining_dialogs = []
            async for dialog in client.iter_dialogs():
                remaining_dialogs.append(dialog)

            for dialog in remaining_dialogs:
                should_delete = False

                if cleanup_settings.get('personal_chats', False) and dialog.is_user and not dialog.entity.bot:
                    should_delete = True
                elif cleanup_settings.get('bot_chats', False) and dialog.is_user and dialog.entity.bot:
                    should_delete = True

                if should_delete:
                    success = await self._delete_dialog_with_retry(client, dialog, progress)
                    if success:
                        count += 1

        except Exception as e:
            progress.add_error(f"Error in final check: {e}")

        return count

    async def _delete_dialog_with_retry(self, client, dialog, progress: CleanupProgress, max_retries: int = 3) -> bool:
        """Delete dialog with retry logic and flood wait handling"""
        for attempt in range(max_retries):
            try:
                await client(DeleteHistoryRequest(
                    peer=dialog.entity,
                    max_id=0,
                    just_clear=False,
                    revoke=True
                ))
                return True
                
            except FloodWaitError as e:
                wait_time = min(e.seconds, 300)  # Cap at 5 minutes
                progress.add_error(f"Rate limited deleting {dialog.name}: waiting {wait_time}s")
                await asyncio.sleep(wait_time)
                continue
                
            except Exception as e:
                if attempt == max_retries - 1:
                    progress.add_error(f"Failed to delete dialog {dialog.name} after {max_retries} attempts: {e}")
                await asyncio.sleep(0.5 * (attempt + 1))
                continue

        return False

    async def get_cleanup_preview(self, session_data: Dict[str, Any], cleanup_settings: Dict[str, bool]) -> Dict[str, Any]:
        """Get preview of what will be cleaned without actually cleaning"""
        client = await self.client_service.get_client_from_session(session_data)
        preview = {
            'personal_chats': [],
            'bot_chats': [],
            'groups': [],
            'channels': [],
            'contacts_count': 0,
            'telegram_chats': [],
            'spambot_chats': []
        }

        try:
            await client.connect()

            if not await client.is_user_authorized():
                return {'error': 'Session invalid'}

            # Get dialogs for preview
            dialogs = []
            async for dialog in client.iter_dialogs():
                dialogs.append(dialog)

            # Categorize dialogs
            for dialog in dialogs:
                if cleanup_settings.get('personal_chats', False) and dialog.is_user and not dialog.entity.bot:
                    preview['personal_chats'].append({
                        'name': dialog.name,
                        'id': dialog.entity.id
                    })
                elif cleanup_settings.get('bot_chats', False) and dialog.is_user and dialog.entity.bot:
                    preview['bot_chats'].append({
                        'name': dialog.name,
                        'id': dialog.entity.id
                    })
                elif cleanup_settings.get('groups', False) and isinstance(dialog.entity, (Chat, Channel)):
                    if isinstance(dialog.entity, Channel) and dialog.entity.megagroup:
                        preview['groups'].append({
                            'name': dialog.name,
                            'id': dialog.entity.id,
                            'type': 'supergroup'
                        })
                    elif isinstance(dialog.entity, Chat):
                        preview['groups'].append({
                            'name': dialog.name,
                            'id': dialog.entity.id,
                            'type': 'group'
                        })
                elif cleanup_settings.get('channels', False) and isinstance(dialog.entity, Channel) and not dialog.entity.megagroup:
                    preview['channels'].append({
                        'name': dialog.name,
                        'id': dialog.entity.id
                    })

            # Get contacts count if needed
            if cleanup_settings.get('contacts', False):
                try:
                    from telethon.tl.functions.contacts import GetContactsRequest
                    result = await client(GetContactsRequest(hash=0))
                    if hasattr(result, 'contacts'):
                        preview['contacts_count'] = len(result.contacts)
                except:
                    preview['contacts_count'] = 0

            return preview

        except Exception as e:
            return {'error': str(e)}
        finally:
            try:
                await client.disconnect()
            except:
                pass