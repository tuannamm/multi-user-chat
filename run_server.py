#!/usr/bin/env python3
"""
Script để chạy Multi-User Chat Server
"""

import sys
import os

# Thêm src directory vào Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from server.chat_server import main

if __name__ == "__main__":
    main()