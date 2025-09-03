import re
import logging
from typing import Optional, Dict, Any, List
from telethon.errors import PhoneNumberInvalidError

logger = logging.getLogger(__name__)

class ValidationError(Exception):
    """Custom validation error"""
    pass

class InputValidator:
    """Input validation utilities"""
    
    @staticmethod
    def validate_phone_number(phone: str) -> str:
        """Validate and normalize phone number"""
        if not phone:
            raise ValidationError("Phone number is required")
        
        # Remove all non-digit characters except +
        cleaned = re.sub(r'[^\d+]', '', phone.strip())
        
        # Must start with + and have 10-15 digits
        if not re.match(r'^\+\d{10,15}$', cleaned):
            raise ValidationError(
                "Phone number must be in international format (+1234567890)"
            )
        
        return cleaned
    
    @staticmethod
    def validate_telegram_id(telegram_id: str) -> int:
        """Validate Telegram ID"""
        if not telegram_id:
            raise ValidationError("Telegram ID is required")
        
        try:
            tid = int(telegram_id.strip())
            if tid <= 0:
                raise ValidationError("Telegram ID must be positive")
            if tid > 2**63 - 1:  # Max int64
                raise ValidationError("Telegram ID too large")
            return tid
        except ValueError:
            raise ValidationError("Telegram ID must be a number")
    
    @staticmethod
    def validate_cleanup_settings(settings: Dict[str, Any]) -> Dict[str, bool]:
        """Validate cleanup settings"""
        if not isinstance(settings, dict):
            raise ValidationError("Settings must be a dictionary")
        
        valid_options = {
            'personal_chats', 'bot_chats', 'groups', 
            'channels', 'contacts', 'telegram_chat', 'spambot_chat'
        }
        
        validated = {}
        for key, value in settings.items():
            if key not in valid_options:
                logger.warning(f"Unknown cleanup option: {key}")
                continue
            
            validated[key] = bool(value)
        
        # Ensure at least one option is selected
        if not any(validated.values()):
            raise ValidationError("At least one cleanup option must be selected")
        
        return validated
    
    @staticmethod
    def validate_url(url: str) -> str:
        """Validate URL format"""
        if not url:
            raise ValidationError("URL is required")
        
        url = url.strip()
        if not re.match(r'^https?://', url):
            raise ValidationError("URL must start with http:// or https://")
        
        # Basic URL validation
        url_pattern = re.compile(
            r'^https?://'  # http:// or https://
            r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain
            r'localhost|'  # localhost
            r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # IP
            r'(?::\d+)?'  # optional port
            r'(?:/?|[/?]\S+)$', re.IGNORECASE
        )
        
        if not url_pattern.match(url):
            raise ValidationError("Invalid URL format")
        
        return url
    
    @staticmethod
    def validate_confirmation_text(text: str, expected: str = "DELETE") -> bool:
        """Validate confirmation text for destructive actions"""
        if not text:
            return False
        
        return text.strip().upper() == expected.upper()
    
    @staticmethod
    def sanitize_text(text: str, max_length: int = 1000) -> str:
        """Sanitize text input"""
        if not text:
            return ""
        
        # Remove control characters except newlines and tabs
        sanitized = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
        
        # Limit length
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length] + "..."
        
        return sanitized.strip()
    
    @staticmethod
    def validate_session_data(session_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate session data structure"""
        required_fields = ['id', 'phone_number', 'session_file']
        
        for field in required_fields:
            if field not in session_data:
                raise ValidationError(f"Missing required field: {field}")
        
        # Validate types
        if not isinstance(session_data['id'], int):
            raise ValidationError("Session ID must be an integer")
        
        # Validate phone number
        try:
            InputValidator.validate_phone_number(session_data['phone_number'])
        except ValidationError as e:
            raise ValidationError(f"Invalid phone number in session: {e}")
        
        return session_data

class SecurityValidator:
    """Security-focused validation"""
    
    @staticmethod
    def is_safe_filename(filename: str) -> bool:
        """Check if filename is safe (no path traversal)"""
        if not filename:
            return False
        
        # Check for path traversal attempts
        dangerous_patterns = ['..', '/', '\\', ':', '*', '?', '"', '<', '>', '|']
        return not any(pattern in filename for pattern in dangerous_patterns)
    
    @staticmethod
    def validate_admin_action(user_id: int, action: str) -> bool:
        """Validate admin actions"""
        from config import ADMIN_IDS
        
        if user_id not in ADMIN_IDS:
            logger.warning(f"Non-admin user {user_id} attempted admin action: {action}")
            return False
        
        return True
    
    @staticmethod
    def check_suspicious_activity(user_id: int, action: str, details: str = None) -> bool:
        """Check for suspicious activity patterns"""
        # This could be expanded with ML-based detection
        suspicious_keywords = [
            'script', 'bot', 'automated', 'mass', 'bulk', 'spam'
        ]
        
        if details:
            details_lower = details.lower()
            if any(keyword in details_lower for keyword in suspicious_keywords):
                logger.warning(f"Suspicious activity detected - User {user_id}: {action} - {details}")
                return True
        
        return False