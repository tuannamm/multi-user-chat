"""
Utility functions for Multi-User Chat Application
Các hàm tiện ích cho ứng dụng chat đa người dùng

Author: Nhom Do An VB2
Date: 09/20
"""

import logging
import os
import sys
from datetime import datetime
from typing import Optional


def setup_logging(name: str, log_level: str = "INFO", log_file: Optional[str] = None) -> logging.Logger:
    """
    Thiết lập logging cho ứng dụng
    
    Args:
        name: Tên của logger
        log_level: Mức độ logging (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Đường dẫn file log (None để chỉ log ra console)
        
    Returns:
        Logger object đã được cấu hình
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Xóa handlers cũ nếu có
    logger.handlers.clear()
    
    # Formatter cho log messages
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler nếu được chỉ định
    if log_file:
        # Tạo thư mục logs nếu chưa tồn tại
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger


def format_timestamp(timestamp: Optional[datetime] = None) -> str:
    """
    Format timestamp thành string
    
    Args:
        timestamp: Datetime object (None để dùng thời gian hiện tại)
        
    Returns:
        Formatted timestamp string
    """
    if timestamp is None:
        timestamp = datetime.now()
    
    return timestamp.strftime("%Y-%m-%d %H:%M:%S")


def safe_print(message: str, encoding: str = 'utf-8'):
    """
    In message một cách an toàn, xử lý encoding issues
    
    Args:
        message: Message cần in
        encoding: Encoding sử dụng
    """
    try:
        print(message)
    except UnicodeEncodeError:
        # Fallback nếu có lỗi encoding
        print(message.encode(encoding, errors='replace').decode(encoding))


def validate_port(port: int) -> bool:
    """
    Validate port number
    
    Args:
        port: Port number cần validate
        
    Returns:
        True nếu port hợp lệ, False otherwise
    """
    return 1024 <= port <= 65535


def validate_host(host: str) -> bool:
    """
    Validate hostname/IP address (cơ bản)
    
    Args:
        host: Hostname hoặc IP address
        
    Returns:
        True nếu host hợp lệ, False otherwise
    """
    if not host:
        return False
    
    # Kiểm tra cơ bản - có thể mở rộng thêm
    if host == "localhost":
        return True
        
    # Kiểm tra IP address đơn giản
    if host.count('.') == 3:
        parts = host.split('.')
        try:
            for part in parts:
                num = int(part)
                if not (0 <= num <= 255):
                    return False
            return True
        except ValueError:
            return False
    
    # Kiểm tra hostname (chỉ ký tự hợp lệ)
    valid_chars = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-')
    return all(c in valid_chars for c in host) and not host.startswith('-') and not host.endswith('-')


def truncate_message(message: str, max_length: int = 100) -> str:
    """
    Cắt ngắn message nếu quá dài
    
    Args:
        message: Message gốc
        max_length: Độ dài tối đa
        
    Returns:
        Message đã được cắt ngắn
    """
    if len(message) <= max_length:
        return message
    
    return message[:max_length-3] + "..."


def parse_command(user_input: str) -> tuple:
    """
    Parse user input thành command và arguments
    
    Args:
        user_input: Input từ user
        
    Returns:
        Tuple (command: str, args: list)
    """
    user_input = user_input.strip()
    if not user_input:
        return "", []
    
    if user_input.startswith('/'):
        parts = user_input[1:].split()
        command = parts[0].lower() if parts else ""
        args = parts[1:] if len(parts) > 1 else []
        return command, args
    else:
        return "message", [user_input]


def get_local_ip():
    """
    Lấy local IP address của máy
    
    Returns:
        Local IP address string
    """
    import socket
    try:
        # Kết nối đến một địa chỉ để lấy local IP
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
        return local_ip
    except Exception:
        return "127.0.0.1"


def clear_screen():
    """Clear terminal screen"""
    os.system('cls' if os.name == 'nt' else 'clear')


def print_banner(title: str):
    """
    In banner cho ứng dụng
    
    Args:
        title: Tiêu đề của banner
    """
    banner_width = max(50, len(title) + 10)
    border = "=" * banner_width
    
    print(border)
    print(f"{title:^{banner_width}}")
    print(border)


def print_help():
    """In help message cho user"""
    help_text = """
╔══════════════════════════════════════════════════════════════╗
║                        CHAT COMMANDS                         ║
╠══════════════════════════════════════════════════════════════╣
║ /help                    - Hiển thị hướng dẫn này            ║
║ /list                    - Hiển thị danh sách user online    ║
║ /quit hoặc /exit         - Thoát khỏi chat                   ║
║ @username <message>      - Gửi tin nhắn riêng tư             ║
║ <message>               - Gửi tin nhắn công khai             ║
╚══════════════════════════════════════════════════════════════╝
"""
    print(help_text)


class Colors:
    """ANSI color codes cho terminal"""
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    END = '\033[0m'  # Reset color


def colored_print(message: str, color: str = Colors.WHITE):
    """
    In message với màu sắc
    
    Args:
        message: Message cần in
        color: Màu sắc (từ Colors class)
    """
    print(f"{color}{message}{Colors.END}")


def format_message_display(sender: str, content: str, timestamp: str, is_private: bool = False, recipient: str = "") -> str:
    """
    Format message để hiển thị trên client
    
    Args:
        sender: Người gửi
        content: Nội dung
        timestamp: Thời gian
        is_private: Có phải private message không
        recipient: Người nhận (nếu là private message)
        
    Returns:
        Formatted message string
    """
    time_part = f"{Colors.CYAN}[{timestamp}]{Colors.END}"
    
    if is_private:
        sender_part = f"{Colors.MAGENTA}{sender} -> {recipient}{Colors.END}"
        return f"{time_part} {sender_part}: {content}"
    else:
        sender_part = f"{Colors.GREEN}{sender}{Colors.END}"
        return f"{time_part} {sender_part}: {content}"