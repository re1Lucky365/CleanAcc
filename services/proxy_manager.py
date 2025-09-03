import asyncio
import random
import aiohttp
import redis.asyncio as redis
from typing import Optional, Dict, List, Any
import re

from database import Database


class ProxyManager:
    """Enhanced manager for working with proxies with testing and health monitoring"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.proxy_key = "proxy_list"
        self.tested_proxy_key = "tested_proxy_list"
        self.failed_proxy_key = "failed_proxy_list"
        self.update_task = None
        self.test_task = None
        self.logger = logging.getLogger(__name__)
    
    async def start_background_update(self):
        """Start background proxy update and testing"""
        self.update_task = asyncio.create_task(self._background_update_loop())
        self.test_task = asyncio.create_task(self._background_test_loop())
    
    async def stop_background_update(self):
        """Stop background proxy update and testing"""
        if self.update_task:
            self.update_task.cancel()
            try:
                await self.update_task
            except asyncio.CancelledError:
                pass
        
        if self.test_task:
            self.test_task.cancel()
            try:
                await self.test_task
            except asyncio.CancelledError:
                pass
    
    async def _background_update_loop(self):
        """Background proxy update loop every 30 minutes"""
        while True:
            try:
                await self.update_proxy_list()
                await asyncio.sleep(1800)  # 30 minutes
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Proxy update error: {e}")
                await asyncio.sleep(300)  # Retry after 5 minutes on error
    
    async def update_proxy_list(self):
        """Update proxy list from URL"""
        try:
            proxy_url = await Database.get_proxy_url()
            if not proxy_url:
                print("Proxy URL not configured")
                return
            
            # Download proxy list
            async with aiohttp.ClientSession() as session:
                async with session.get(proxy_url, timeout=30) as response:
                    if response.status == 200:
                        content = await response.text()
                        proxy_list = self._parse_proxy_list(content)
                        
                        if proxy_list:
                            # Clear old list
                            await self.redis.delete(self.proxy_key)
                            
                            # Clear old lists
                            await self.redis.delete(self.proxy_key)
                            await self.redis.delete(self.tested_proxy_key)
                            await self.redis.delete(self.failed_proxy_key)
                            
                            # Add new proxies
                            for proxy in proxy_list:
                                await self.redis.lpush(self.proxy_key, str(proxy))
                            
                            self.logger.info(f"Updated {len(proxy_list)} proxies")
                            
                            # Start testing new proxies
                            await self._test_proxy_batch(proxy_list[:10])  # Test first 10
                        else:
                            self.logger.warning("Failed to parse proxies from URL")
                    else:
                        self.logger.error(f"Proxy download error: HTTP {response.status}")
        
        except Exception as e:
            self.logger.error(f"Proxy update error: {e}")
    
    def _parse_proxy_list(self, content: str) -> List[Dict[str, Any]]:
        """Parse proxy list from text"""
        proxy_list = []
        lines = content.strip().split('\n')
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            # Support for different formats
            # host:port
            # host:port:user:pass
            # user:pass@host:port
            
            proxy = self._parse_proxy_line(line)
            if proxy:
                proxy_list.append(proxy)
        
        return proxy_list
    
    def _parse_proxy_line(self, line: str) -> Optional[Dict[str, Any]]:
        """Parse one proxy line"""
        try:
            # Format user:pass@host:port
            if '@' in line:
                auth_part, host_part = line.split('@', 1)
                if ':' in auth_part and ':' in host_part:
                    user, password = auth_part.split(':', 1)
                    host, port = host_part.split(':', 1)
                    return {
                        'host': host.strip(),
                        'port': int(port.strip()),
                        'user': user.strip(),
                        'pass': password.strip()
                    }
            
            # Format host:port:user:pass
            parts = line.split(':')
            if len(parts) == 4:
                host, port, user, password = parts
                return {
                    'host': host.strip(),
                    'port': int(port.strip()),
                    'user': user.strip(),
                    'pass': password.strip()
                }
            
            # Format host:port
            elif len(parts) == 2:
                host, port = parts
                return {
                    'host': host.strip(),
                    'port': int(port.strip()),
                    'user': None,
                    'pass': None
                }
            
        except (ValueError, IndexError) as e:
            self.logger.warning(f"Error parsing proxy line '{line}': {e}")
        
        return None
    
    async def _background_test_loop(self):
        """Background loop to test proxies periodically"""
        while True:
            try:
                await asyncio.sleep(300)  # Test every 5 minutes
                await self._test_random_proxies()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in proxy testing loop: {e}")
                await asyncio.sleep(60)
    
    async def _test_random_proxies(self, count: int = 5):
        """Test random untested proxies"""
        try:
            proxy_count = await self.redis.llen(self.proxy_key)
            if proxy_count == 0:
                return
            
            # Get random proxies to test
            test_count = min(count, proxy_count)
            proxies_to_test = []
            
            for _ in range(test_count):
                random_index = random.randint(0, proxy_count - 1)
                proxy_str = await self.redis.lindex(self.proxy_key, random_index)
                if proxy_str:
                    proxy = eval(proxy_str)  # TODO: Replace with json.loads
                    proxies_to_test.append(proxy)
            
            await self._test_proxy_batch(proxies_to_test)
            
        except Exception as e:
            self.logger.error(f"Error testing random proxies: {e}")
    
    async def _test_proxy_batch(self, proxies: List[Dict[str, Any]]):
        """Test a batch of proxies concurrently"""
        if not proxies:
            return
        
        tasks = [self.test_proxy(proxy) for proxy in proxies]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for proxy, result in zip(proxies, results):
            if isinstance(result, bool) and result:
                await self._move_proxy_to_tested(proxy)
            else:
                await self._move_proxy_to_failed(proxy)
    
    async def _move_proxy_to_tested(self, proxy: Dict[str, Any]):
        """Move proxy to tested list"""
        try:
            proxy_str = str(proxy)
            await self.redis.lpush(self.tested_proxy_key, proxy_str)
            await self.redis.lrem(self.proxy_key, 1, proxy_str)
            
            # Keep only last 100 tested proxies
            await self.redis.ltrim(self.tested_proxy_key, 0, 99)
            
        except Exception as e:
            self.logger.error(f"Error moving proxy to tested: {e}")
    
    async def _move_proxy_to_failed(self, proxy: Dict[str, Any]):
        """Move proxy to failed list"""
        try:
            proxy_str = str(proxy)
            await self.redis.lpush(self.failed_proxy_key, proxy_str)
            await self.redis.lrem(self.proxy_key, 1, proxy_str)
            
            # Keep only last 50 failed proxies for analysis
            await self.redis.ltrim(self.failed_proxy_key, 0, 49)
            
        except Exception as e:
            self.logger.error(f"Error moving proxy to failed: {e}")
    
    async def get_proxy_stats(self) -> Dict[str, int]:
        """Get proxy statistics"""
        try:
            return {
                'total': await self.redis.llen(self.proxy_key),
                'tested': await self.redis.llen(self.tested_proxy_key),
                'failed': await self.redis.llen(self.failed_proxy_key)
            }
        except Exception as e:
            self.logger.error(f"Error getting proxy stats: {e}")
            return {'total': 0, 'tested': 0, 'failed': 0}
    
    async def get_random_proxy(self) -> Optional[Dict[str, Any]]:
        """Get random tested proxy with fallback"""
        try:
            # First try to get a tested working proxy
            tested_count = await self.redis.llen(self.tested_proxy_key)
            if tested_count > 0:
                random_index = random.randint(0, tested_count - 1)
                proxy_str = await self.redis.lindex(self.tested_proxy_key, random_index)
                if proxy_str:
                    return eval(proxy_str)  # TODO: Replace with json.loads
            
            # Fallback to untested proxies
            proxy_count = await self.redis.llen(self.proxy_key)
            if proxy_count > 0:
                random_index = random.randint(0, proxy_count - 1)
                proxy_str = await self.redis.lindex(self.proxy_key, random_index)
                if proxy_str:
                    proxy = eval(proxy_str)  # TODO: Replace with json.loads
                    # Test this proxy before returning
                    if await self.test_proxy(proxy):
                        await self._move_proxy_to_tested(proxy)
                        return proxy
                    else:
                        await self._move_proxy_to_failed(proxy)
            
        except Exception as e:
            self.logger.error(f"Error getting proxy: {e}")
        
        return None
    
    async def get_proxy_count(self) -> int:
        """Get number of available proxies (tested + untested)"""
        try:
            total = await self.redis.llen(self.proxy_key)
            tested = await self.redis.llen(self.tested_proxy_key)
            return total + tested
        except Exception as e:
            self.logger.error(f"Error getting proxy count: {e}")
            return 0
    
    async def test_proxy(self, proxy: Dict[str, Any]) -> bool:
        """Test proxy functionality with multiple endpoints"""
        test_urls = [
            'http://httpbin.org/ip',
            'http://icanhazip.com',
            'http://ipinfo.io/ip'
        ]
        
        proxy_url = f"http://{proxy['host']}:{proxy['port']}"
        auth = None
        
        if proxy.get('user') and proxy.get('pass'):
            auth = aiohttp.BasicAuth(proxy['user'], proxy['pass'])
        
        success_count = 0
        for test_url in test_urls:
            try:
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                    async with session.get(
                        test_url,
                        proxy=proxy_url,
                        proxy_auth=auth
                    ) as response:
                        if response.status == 200:
                            success_count += 1
                            break  # One success is enough
            except Exception:
                continue
        
        success = success_count > 0
        if success:
            self.logger.debug(f"Proxy {proxy['host']}:{proxy['port']} test passed")
        else:
            self.logger.debug(f"Proxy {proxy['host']}:{proxy['port']} test failed")
        
        return success
