"""
Client Handler for Multi-User Chat Application
Xử lý individual client connections cho chat server

Author: Nhom Do An VB2
Date: 09/20
"""

import socket
import threading
import sys
import os
from typing import Optional, TYPE_CHECKING

# Thêm parent directory vào Python path để import common modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.protocol import MessageType, ChatMessage, Protocol, encode_message, decode_message
from common.utils import setup_logging, Colors, colored_print

# Index Map Emojis
EMOJI_MAP = {
    # Cảm xúc cơ bản
    ":)": "😊",     # Mặt cười
    ":(": "😞",     # Mặt buồn
    ":D": "😁",     # Cười toe toét
    ";)": "😉",     # Nháy mắt
    ":P": "😜",     # Lè lưỡi
    ":|": "😐",     # Mặt trung lập
    ":O": "😮",     # Ngạc nhiên
    "XD": "😆",     # Cười chảy nước mắt
    
    # Phản ứng
    "^^": "😄",     # Cười mỉm
    "o.O": "🤨",    # Nghi ngờ, nhướng mày
    "T_T": "😭",    # Khóc lớn
    "8)": "😎",     # Đeo kính râm
    "O_o": "😳",    # Ngượng ngùng/Sốc
    
    # Tình yêu và Hành động
    "<3": "❤️",    # Trái tim
    "</3": "💔",   # Trái tim tan vỡ
    ":*": "😘",     # Hôn
    "ok": "👌",     # OK tay
    "yey": "🥳",    # Ăn mừng
    "hi": "👋",     # Chào tay
    "bye": "👋",    # Tạm biệt
    
    # Các biểu tượng
    "(y)": "👍",    # Thích (Like)
    "(n)": "👎",    # Không thích (Dislike)
    ":fire:": "🔥", # Lửa/Tuyệt vời
    ":star:": "⭐", # Ngôi sao
    ":bell:": "🔔", # Chuông
    
    # Đồ ăn và Địa điểm (cho vui)
    ":pizza:": "🍕", 
    ":coffee:": "☕",
    ":house:": "🏠",
    ":car:": "🚗"
}

# Avoid circular import
if TYPE_CHECKING:
    from .chat_server import ChatServer


class ClientHandler:
    """
    Handler class cho một client connection
    Xử lý communication với một client cụ thể
    """

    def __init__(self, client_socket: socket.socket, client_address: tuple, server: 'ChatServer'):
        """
        Khởi tạo ClientHandler

        Args:
            client_socket: Socket connection với client
            client_address: Địa chỉ của client (host, port)
            server: Reference tới ChatServer instance
        """
        self.client_socket = client_socket
        self.client_address = client_address
        self.server = server
        self.username: Optional[str] = None
        self.authenticated = False
        self.running = False
        self.client_removed = False  # Flag để tránh double removal

        # Buffer để lưu partial messages
        self.receive_buffer = ""
        self.buffer_lock = threading.Lock()

        # Logging setup
        log_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                               "logs", "server.log")
        self.logger = setup_logging(f"ClientHandler-{client_address[0]}:{client_address[1]}", "DEBUG", log_file)

        self.logger.info(f"ClientHandler created for {client_address}")

    def handle(self):
        """
        Main method xử lý client connection
        Chạy trong separate thread cho mỗi client
        """
        self.running = True

        try:
            # Authenticate client trước
            if not self._authenticate():
                self.disconnect()
                return

            # Main message receiving loop
            self._receive_messages()

        except Exception as e:
            self.logger.error(f"Error handling client {self.client_address}: {e}")
        finally:
            self.disconnect()

    """
        [6]. Function dùng để authenticate client và lấy username
        + Trả về True nếu authentication thành công, False otherwise
    """
    def _authenticate(self) -> bool:
        try:
            # [6]. Gửi welcome message và yêu cầu username
            welcome_msg = ChatMessage(
                MessageType.NOTIFICATION,
                "SERVER",
                "Chào mừng đến với Multi-User Chat! Vui lòng nhập username của bạn:"
            )
            self.send_message(welcome_msg)
            # end của bước 6

            # [10]. Nhận username từ client và validate
            # Giới hạn thời gian chờ để tránh treo connection
            self.client_socket.settimeout(30.0)  # 30 giây timeout cho authentication

            raw_data = self.client_socket.recv(Protocol.BUFFER_SIZE)
            if not raw_data:
                return False

            # Decode message
            message_data = raw_data.decode('utf-8').strip()

            # Parse username (có thể là JSON hoặc plain text)
            try:
                message = ChatMessage.from_json(message_data)
                proposed_username = message.content.strip()
            except:
                proposed_username = message_data.strip()

            # [10]. Validate username
            is_valid, error_msg = Protocol.validate_username(proposed_username)
            if not is_valid:
                error_response = Protocol.create_error_message("SERVER", error_msg)
                self.send_message(error_response)
                return False

            # Thử add client vào server
            if self.server.add_client(proposed_username, self): # [13]. bước 13 add_client trả về true hoặc false
                self.username = proposed_username
                self.authenticated = True

                # [14]. Gửi success message
                success_msg = ChatMessage(
                    MessageType.SUCCESS,
                    "SERVER",
                    f"Xin chào {self.username}! Bạn đã tham gia chat room thành công."
                )
                self.send_message(success_msg)

                # Remove timeout sau khi authentication
                self.client_socket.settimeout(None)

                self.logger.info(f"Client {self.client_address} authenticated as {self.username}")
                return True
            else:
                # Username đã tồn tại
                error_msg = Protocol.create_error_message(
                    "SERVER",
                    f"Username '{proposed_username}' đã được sử dụng. Vui lòng chọn username khác."
                )
                self.send_message(error_msg)
                return False

        except socket.timeout:
            self.logger.warning(f"Authentication timeout for {self.client_address}")
            timeout_msg = Protocol.create_error_message("SERVER", "Authentication timeout. Kết nối bị đóng.")
            try:
                self.send_message(timeout_msg)
            except:
                pass
            return False
        except Exception as e:
            self.logger.error(f"Authentication error for {self.client_address}: {e}")
            return False
  

    """
        Main loop nhận messages từ client
        Chạy trong thread riêng biệt, chạy liên tục cho đến khi client disconnect hoặc lỗi (running = False)
        Những step nhận message: [23]
    """
    def _receive_messages(self):
        while self.running:
            try:
                # Nhận data từ socket
                raw_data = self.client_socket.recv(Protocol.BUFFER_SIZE)

                # Nếu không nhận được data -> client đã đóng connection -> thoát loop
                if not raw_data:
                    self.logger.info(f"Client {self.username} closed connection")
                    break

                # Decode data
                data_str = raw_data.decode('utf-8')

                # Add to buffer
                with self.buffer_lock:
                    self.receive_buffer += data_str # ghép dữ liệu mới nhận vào buffer

                    # Process complete messages (separated by MESSAGE_DELIMITER)
                    """
                        Một message có thể chưa tới hết (vì TCP không đảm bảo phân gói đúng ranh giới).
                        Giải pháp: lưu dữ liệu vào buffer, chỉ khi thấy MESSAGE_DELIMITER (ví dụ \n hoặc ;) thì mới cắt ra 1 message hoàn chỉnh.
                        split(..., 1) đảm bảo chỉ cắt message đầu tiên, phần còn lại để lại buffer.
                        strip() để loại bỏ khoảng trắng/thừa
                    """
                    while Protocol.MESSAGE_DELIMITER in self.receive_buffer:
                        message_str, self.receive_buffer = self.receive_buffer.split(Protocol.MESSAGE_DELIMITER, 1)
                        message_str = message_str.strip()

                        if message_str:
                            # [25]. Xử lý message nhận được
                            self._process_message(message_str)

            except socket.error as e:
                if self.running:
                    self.logger.error(f"Socket error receiving from {self.username}: {e}")
                break
            except Exception as e:
                self.logger.error(f"Error receiving from {self.username}: {e}")
                break

    """
        Xử lý một message nhận được từ client
        Các bước xử lý message: [25] 
    """
    def _process_message(self, message_str: str):
        """
        Process một message từ client

        Args:
            message_str: Raw message string từ client
        """
        try:
            # [25]. Parse message
            message = ChatMessage.from_json(message_str)

            # Validate sender
            if message.sender != self.username:
                self.logger.warning(f"Message sender mismatch: {message.sender} vs {self.username}")
                return

            # --- START: LOGIC XỬ LÝ EMOJI ---
            if message.type in [MessageType.PUBLIC, MessageType.PRIVATE]:
                original_content = message.content
                processed_content = original_content
                
                # Áp dụng thay thế Emoji
                for text, emoji in EMOJI_MAP.items():
                    processed_content = processed_content.replace(text, emoji)
                
                # Cập nhật nội dung của đối tượng message trước khi gửi lên server
                message.content = processed_content

                # Ghi log sự thay đổi (Tùy chọn)
                if original_content != processed_content:
                    self.logger.debug(f"Emoji replaced: '{original_content[:30]}...' -> '{processed_content[:30]}...'")
            # --- END: LOGIC XỬ LÝ EMOJI ---

            # Log received message
            self.logger.debug(f"Received from {self.username}: {message.type.value} - {message.content[:50]}...")

            # [26]. Handle different message types (đẩy message lên server xử lý)
            if message.type in [MessageType.PUBLIC, MessageType.PRIVATE, MessageType.LIST_USERS]:
                # Forward to server để xử lý
                self.server.handle_message(self.username, message)
            elif message.type == MessageType.LEAVE:
                # Handle LEAVE message
                self.logger.info(f"Processing LEAVE message from {self.username}")
                self.server.handle_message(self.username, message)
                self.client_removed = True
                self.running = False
            else:
                self.logger.warning(f"Unsupported message type from {self.username}: {message.type}")

        except Exception as e:
            self.logger.error(f"Error processing message from {self.username}: {e}")
            error_msg = Protocol.create_error_message("SERVER", "Lỗi xử lý tin nhắn")
            self.send_message(error_msg)

    def send_message(self, message: ChatMessage):
        try:
            encoded_data = encode_message(message)
            self.client_socket.sendall(encoded_data)

            self.logger.debug(f"Sent to {self.username or self.client_address}: {message.type.value} - {message.content[:50]}...")

        except Exception as e:
            self.logger.error(f"Error sending message to {self.username or self.client_address}: {e}")
            raise

    def disconnect(self):
        """
        Disconnect client một cách graceful
        """
        if not self.running:
            return

        self.running = False

        try:
            # Remove client from server nếu đã authenticated và chưa được remove
            if self.authenticated and self.username and not self.client_removed:
                self.server.remove_client(self.username)
                self.client_removed = True

            # Close socket
            self.client_socket.close()

            self.logger.info(f"Client {self.username or self.client_address} disconnected")

        except Exception as e:
            self.logger.error(f"Error disconnecting client {self.username or self.client_address}: {e}")

    def is_connected(self) -> bool:
        """
        Kiểm tra xem client còn kết nối không

        Returns:
            True nếu client còn connected, False otherwise
        """
        return self.running and self.client_socket.fileno() != -1

    def get_client_info(self) -> dict:
        """
        Lấy thông tin client

        Returns:
            Dictionary chứa thông tin client
        """
        return {
            'username': self.username,
            'address': self.client_address,
            'authenticated': self.authenticated,
            'connected': self.is_connected()
        }

    def __str__(self) -> str:
        """String representation of ClientHandler"""
        return f"ClientHandler(username={self.username}, address={self.client_address}, connected={self.is_connected()})"