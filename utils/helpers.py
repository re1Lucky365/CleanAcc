import re
from typing import Optional


def is_valid_phone(phone: str) -> bool:
    """Phone number validation check"""
    # Remove all spaces and hyphens
    phone = re.sub(r'[\s\-\(\)]', '', phone)
    
    # Check international number format
    pattern = r'^\+[1-9]\d{1,14}$'
    return bool(re.match(pattern, phone))


def format_phone(phone: str) -> str:
    """Phone number formatting"""
    return re.sub(r'[\s\-\(\)]', '', phone)


def mask_phone(phone: str) -> str:
    """Phone number masking"""
    if len(phone) < 4:
        return phone
    
    return phone[:3] + '*' * (len(phone) - 6) + phone[-3:]


def format_file_size(size_bytes: int) -> str:
    """File size formatting"""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB"]
    i = 0
    
    while size_bytes >= 1024 and i < len(size_names) - 1:
        size_bytes /= 1024.0
        i += 1
    
    return f"{size_bytes:.1f} {size_names[i]}"


def validate_telegram_id(telegram_id: str) -> Optional[int]:
    """Telegram ID validation"""
    try:
        tid = int(telegram_id)
        if tid > 0:
            return tid
    except ValueError:
        pass
    
    return None


def is_url(text: str) -> bool:
    """Check if text is URL"""
    url_pattern = re.compile(
        r'^https?://'  # http:// или https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
        r'localhost|'  # localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or IP
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
    
    return bool(url_pattern.match(text))


def escape_html(text: str) -> str:
    """HTML character escaping"""
    if not text:
        return ""
    
    text = str(text)
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    text = text.replace('"', "&quot;")
    text = text.replace("'", "&#x27;")
    
    return text


def truncate_text(text: str, max_length: int = 50) -> str:
    """Text truncation with ellipsis addition"""
    if len(text) <= max_length:
        return text
    
    return text[:max_length - 3] + "..."
