"""
Protocol definition for Multi-User Chat Application
Định nghĩa protocol và message format cho ứng dụng chat đa người dùng

Author: Nhom Do An VB2
Date: 09/20
"""

import json
import datetime
from typing import Dict, Optional, Any
from enum import Enum


class MessageType(Enum):
    """
    Enum định nghĩa các loại message trong hệ thống chat
    """
    JOIN = "JOIN"                   # User tham gia chat room
    LEAVE = "LEAVE"                # User rời chat room
    PUBLIC = "PUBLIC"              # Tin nhắn công khai (broadcast)
    PRIVATE = "PRIVATE"            # Tin nhắn riêng tư
    LIST_USERS = "LIST_USERS"      # Yêu cầu danh sách user online
    USER_LIST = "USER_LIST"        # Phản hồi danh sách user
    ERROR = "ERROR"                # Thông báo lỗi
    SUCCESS = "SUCCESS"            # Thông báo thành công
    NOTIFICATION = "NOTIFICATION"   # Thông báo hệ thống


class ChatMessage:
    """
    Class đại diện cho một message trong hệ thống chat
    Handles serialization/deserialization của messages
    """

    def __init__(self,
                 msg_type: MessageType,
                 sender: str,
                 content: str = "",
                 recipient: Optional[str] = None,
                 timestamp: Optional[str] = None,
                 **kwargs):
        """
        Khởi tạo ChatMessage object

        Args:
            msg_type: Loại message (MessageType enum)
            sender: Username của người gửi
            content: Nội dung tin nhắn
            recipient: Người nhận (chỉ cho private message)
            timestamp: Thời gian gửi (tự động tạo nếu None)
            **kwargs: Các thuộc tính bổ sung
        """
        self.type = msg_type
        self.sender = sender
        self.content = content
        self.recipient = recipient
        self.timestamp = timestamp or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Lưu các thuộc tính bổ sung
        for key, value in kwargs.items():
            setattr(self, key, value)

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert ChatMessage object thành dictionary

        Returns:
            Dict chứa thông tin message
        """
        data = {
            "type": self.type.value,
            "sender": self.sender,
            "content": self.content,
            "timestamp": self.timestamp
        }

        # Thêm recipient nếu có (cho private message)
        if self.recipient:
            data["recipient"] = self.recipient

        # Thêm các thuộc tính bổ sung
        for attr in dir(self):
            if not attr.startswith('_') and attr not in ['type', 'sender', 'content', 'timestamp', 'recipient']:
                if not callable(getattr(self, attr)):
                    data[attr] = getattr(self, attr)

        return data

    def to_json(self) -> str:
        """
        Convert ChatMessage thành JSON string

        Returns:
            JSON string representation của message
        """
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ChatMessage':
        """
        Tạo ChatMessage object từ dictionary

        Args:
            data: Dictionary chứa thông tin message

        Returns:
            ChatMessage object
        """
        msg_type = MessageType(data.get("type"))
        sender = data.get("sender", "")
        content = data.get("content", "")
        recipient = data.get("recipient")
        timestamp = data.get("timestamp")

        # Lấy các thuộc tính bổ sung
        kwargs = {k: v for k, v in data.items()
                 if k not in ["type", "sender", "content", "recipient", "timestamp"]}

        return cls(msg_type, sender, content, recipient, timestamp, **kwargs)

    @classmethod
    def from_json(cls, json_str: str) -> 'ChatMessage':
        """
        Tạo ChatMessage object từ JSON string

        Args:
            json_str: JSON string chứa thông tin message

        Returns:
            ChatMessage object

        Raises:
            json.JSONDecodeError: Nếu JSON string không hợp lệ
        """
        data = json.loads(json_str)
        return cls.from_dict(data)

    def __str__(self) -> str:
        """String representation of ChatMessage"""
        if self.type == MessageType.PRIVATE:
            return f"[{self.timestamp}] {self.sender} -> {self.recipient}: {self.content}"
        else:
            return f"[{self.timestamp}] {self.sender}: {self.content}"


class Protocol:
    """
    Class chứa các constants và utility methods cho protocol
    """

    # Network constants
    DEFAULT_HOST = "localhost"
    DEFAULT_PORT = 8888
    BUFFER_SIZE = 4096
    MAX_USERNAME_LENGTH = 20
    MAX_MESSAGE_LENGTH = 1000

    # Message delimiters
    MESSAGE_DELIMITER = "\n"

    @staticmethod
    def create_join_message(username: str) -> ChatMessage:
        """
        Tạo message thông báo user join

        Args:
            username: Username của user join

        Returns:
            ChatMessage object
        """
        return ChatMessage(
            MessageType.JOIN,
            username,
            f"{username} đã tham gia chat room"
        )

    @staticmethod
    def create_leave_message(username: str) -> ChatMessage:
        """
        Tạo message thông báo user leave

        Args:
            username: Username của user leave

        Returns:
            ChatMessage object
        """
        return ChatMessage(
            MessageType.LEAVE,
            username,
            f"{username} đã rời khỏi chat room"
        )

    @staticmethod
    def create_public_message(sender: str, content: str) -> ChatMessage:
        """
        Tạo public message

        Args:
            sender: Username của người gửi
            content: Nội dung tin nhắn

        Returns:
            ChatMessage object
        """
        return ChatMessage(MessageType.PUBLIC, sender, content)

    @staticmethod
    def create_private_message(sender: str, recipient: str, content: str) -> ChatMessage:
        """
        Tạo private message

        Args:
            sender: Username của người gửi
            recipient: Username của người nhận
            content: Nội dung tin nhắn

        Returns:
            ChatMessage object
        """
        return ChatMessage(MessageType.PRIVATE, sender, content, recipient)

    @staticmethod
    def create_error_message(sender: str, error_msg: str) -> ChatMessage:
        """
        Tạo error message

        Args:
            sender: Nguồn gây lỗi
            error_msg: Nội dung lỗi

        Returns:
            ChatMessage object
        """
        return ChatMessage(MessageType.ERROR, sender, error_msg)

    @staticmethod
    def create_user_list_message(users: list) -> ChatMessage:
        """
        Tạo message chứa danh sách users online

        Args:
            users: List username của users online

        Returns:
            ChatMessage object
        """
        user_list = ", ".join(users)
        return ChatMessage(
            MessageType.USER_LIST,
            "SERVER",
            f"Users online ({len(users)}): {user_list}",
            users=users
        )

    @staticmethod
    def is_private_message(content: str) -> tuple:
        """
        Kiểm tra xem message có phải là private message không
        Private message format: @username message_content

        Args:
            content: Nội dung message

        Returns:
            Tuple (is_private: bool, recipient: str, actual_content: str)
        """
        content = content.strip()
        if content.startswith('@'):
            parts = content.split(' ', 1)
            if len(parts) >= 2:
                recipient = parts[0][1:]  # Bỏ ký tự @
                actual_content = parts[1]
                return True, recipient, actual_content
            elif len(parts) == 1:
                recipient = parts[0][1:]
                return True, recipient, ""

        return False, "", content

    # Function dùng để validate username
    @staticmethod
    def validate_username(username: str) -> tuple:
        """
        Validate username

        Args:
            username: Username cần validate

        Returns:
            Tuple (is_valid: bool, error_message: str)
        """
        if not username:
            return False, "Username không được để trống"

        if len(username) > Protocol.MAX_USERNAME_LENGTH:
            return False, f"Username không được vượt quá {Protocol.MAX_USERNAME_LENGTH} ký tự"

        # Kiểm tra ký tự đặc biệt
        invalid_chars = ['@', ' ', '\n', '\r', '\t']
        for char in invalid_chars:
            if char in username:
                return False, f"Username không được chứa ký tự '{char}'"

        return True, ""

    @staticmethod
    def validate_message_content(content: str) -> tuple:
        """
        Validate message content

        Args:
            content: Nội dung message cần validate

        Returns:
            Tuple (is_valid: bool, error_message: str)
        """
        if len(content) > Protocol.MAX_MESSAGE_LENGTH:
            return False, f"Message không được vượt quá {Protocol.MAX_MESSAGE_LENGTH} ký tự"

        return True, ""


# Utility functions
def encode_message(message: ChatMessage) -> bytes:
    """
    Encode ChatMessage thành bytes để gửi qua network

    Args:
        message: ChatMessage object

    Returns:
        Bytes representation của message
    """
    json_str = message.to_json()
    return (json_str + Protocol.MESSAGE_DELIMITER).encode('utf-8')


def decode_message(data: bytes) -> ChatMessage:
    """
    Decode bytes thành ChatMessage object

    Args:
        data: Bytes data nhận từ network

    Returns:
        ChatMessage object

    Raises:
        json.JSONDecodeError: Nếu data không phải JSON hợp lệ
        UnicodeDecodeError: Nếu không thể decode bytes
    """
    json_str = data.decode('utf-8').strip()
    return ChatMessage.from_json(json_str)