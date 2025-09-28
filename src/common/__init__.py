"""
Common package for Multi-User Chat Application
Chứa các module dùng chung cho cả server và client

Modules:
- protocol: Message protocol và communication format  
- utils: Utility functions và helpers
"""

from .protocol import (
    MessageType,
    ChatMessage, 
    Protocol,
    encode_message,
    decode_message
)

from .utils import (
    setup_logging,
    format_timestamp,
    Colors,
    colored_print,
    print_help,
    print_banner,
    clear_screen
)

# export common components
__all__ = [
    'MessageType',
    'ChatMessage',
    'Protocol', 
    'encode_message',
    'decode_message',
    'setup_logging',
    'format_timestamp',
    'Colors',
    'colored_print',
    'print_help',
    'print_banner',
    'clear_screen'
]