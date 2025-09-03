import os
from telethon import TelegramClient
from telethon.sessions import StringSession
from typing import Optional, Dict, Any

import config


class TelegramClientService:
    """Service for working with Telegram clients"""
    
    def __init__(self):
        pass
    
    async def create_client(self, phone: str, proxy: Optional[Dict[str, Any]] = None) -> TelegramClient:
        """Create Telegram client"""
        session_name = phone.replace('+', '')
        session_path = os.path.join(config.SESSIONS_DIR, f"{session_name}.session")
        
        # Proxy settings
        proxy_config = None
        if proxy:
            proxy_config = {
                'proxy_type': 'http',
                'addr': proxy['host'],
                'port': proxy['port'],
                'username': proxy.get('user'),
                'password': proxy.get('pass')
            }
        
        # Create client
        client = TelegramClient(
            session_path,
            config.API_ID,
            config.API_HASH,
            proxy=proxy_config
        )
        
        return client
    
    async def get_client_from_session(self, session_data: Dict[str, Any]) -> TelegramClient:
        """Get client from saved session"""
        session_file = session_data['session_file']
        
        # Proxy settings
        proxy_config = None
        if session_data.get('proxy_host'):
            proxy_config = {
                'proxy_type': 'http',
                'addr': session_data['proxy_host'],
                'port': session_data['proxy_port'],
                'username': session_data.get('proxy_user'),
                'password': session_data.get('proxy_pass')
            }
        
        # Create client with existing session
        client = TelegramClient(
            session_file,
            config.API_ID,
            config.API_HASH,
            proxy=proxy_config
        )
        
        return client
    
    async def test_session(self, session_data: Dict[str, Any]) -> bool:
        """Test session functionality"""
        try:
            client = await self.get_client_from_session(session_data)
            await client.connect()
            
            if not await client.is_user_authorized():
                await client.disconnect()
                return False
            
            # Check if we can get information about ourselves
            me = await client.get_me()
            await client.disconnect()
            
            return me is not None
            
        except Exception as e:
            print(f"Session check error: {e}")
            return False