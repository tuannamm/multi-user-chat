"""
Chat Server for Multi-User Chat Application
Server chính xử lý kết nối và quản lý clients

Author: Nhom Do An VB2
Date: 09/2025
"""

import socket
import threading
import sys
import os
import signal
from typing import Dict, List
from datetime import datetime

# Thêm parent directory vào Python path để import common modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.protocol import MessageType, ChatMessage, Protocol, encode_message, decode_message
from common.utils import setup_logging, Colors, colored_print, print_banner
from .client_handler import ClientHandler


class ChatServer:
    """
    Main Chat Server class
    Quản lý server socket, client connections và message broadcasting
    """

    def __init__(self, host: str = Protocol.DEFAULT_HOST, port: int = Protocol.DEFAULT_PORT):
        """
        Khởi tạo Chat Server

        Args:
            host: Server hostname/IP address
            port: Server port number
        """
        self.host = host
        self.port = port
        self.server_socket = None
        self.running = False

        # Quản lý clients: {username: ClientHandler}
        # Danh sách clients hiện tại đang kết nối đến server
        self.clients: Dict[str, ClientHandler] = {} 
        self.clients_lock = threading.RLock()  # Reentrant lock cho thread safety

        # Logging setup
        log_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                               "logs", "server.log")
        self.logger = setup_logging("ChatServer", "DEBUG", log_file)

        # Message history (lưu trong memory)
        self.message_history: List[ChatMessage] = []
        self.max_history_size = 100

        # Statistics
        self.stats = {
            'total_connections': 0,
            'total_messages': 0,
            'server_start_time': datetime.now()
        }

        # Setup signal handlers cho graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame):
        """
        Signal handler cho graceful shutdown
        """
        self.logger.info(f"Received signal {signum}, shutting down server...")
        self.shutdown()

    def start(self):
        """
        Khởi động server
        """
        try:
            # Tạo server socket
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

            # Bind và listen
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(10)  # Queue tối đa 10 connections

            self.running = True
            self.stats['server_start_time'] = datetime.now()

            # Log và in thông báo khởi động
            start_msg = f"Chat Server started on {self.host}:{self.port}"
            self.logger.info(start_msg)

            print_banner("MULTI-USER CHAT SERVER")
            colored_print(f"✓ Server started successfully!", Colors.GREEN)
            colored_print(f"✓ Listening on {self.host}:{self.port}", Colors.CYAN)
            colored_print(f"✓ Waiting for clients to connect...", Colors.YELLOW)
            print(f"{Colors.BLUE}{'='*50}{Colors.END}")

            # Main server loop - chấp nhận connections
            self._accept_connections()

        except Exception as e:
            self.logger.error(f"Error starting server: {e}")
            colored_print(f"✗ Error starting server: {e}", Colors.RED)
            self.shutdown()

    """
        [3]. Function dùng để chấp nhận client connections trong một loop vô hạn
        + Mỗi khi có connection mới, tạo một ClientHandler instance và thread mới để xử lý client đó
        + Cập nhật thống kê connections
    """
    def _accept_connections(self):
        while self.running:
            try:
                # Chấp nhận connection mới
                client_socket, client_address = self.server_socket.accept()
                # Cập nhật thống kê +1 connections
                self.stats['total_connections'] += 1

                self.logger.info(f"New connection from {client_address}")
                colored_print(f"⚡ New connection from {client_address}", Colors.YELLOW)

                # [4]. Tạo ClientHandler mới cho client này (chạy function __init__ trong client_handler.py)
                client_handler = ClientHandler(client_socket, client_address, self)
                
                # [5]. Tạo và start thread để handle client
                client_thread = threading.Thread(
                    target=client_handler.handle,
                    name=f"Client-{client_address[0]}:{client_address[1]}"
                )
                # Đánh dấu thread là daemon để nó tự động kết thúc khi main thread kết thúc
                client_thread.daemon = True
                client_thread.start()

            except OSError:
                # Socket closed - server đang shutdown
                if self.running:
                    self.logger.error("Server socket closed unexpectedly")
                break
            except Exception as e:
                self.logger.error(f"Error accepting connection: {e}")
                if self.running:
                    continue

    """
        [11]. Function dùng để thêm client mới vào server
        + Kiểm tra trùng username
        + Nếu thành công, broadcast join message và gửi user list
        + Cập nhật thống kê clients
    """
    def add_client(self, username: str, client_handler: ClientHandler) -> bool:
        with self.clients_lock:
            # [12]. Kiểm tra trùng username -> nếu có thì trả về false
            if username in self.clients:
                return False
            # [12]. Add client vào client lists
            self.clients[username] = client_handler
            self.logger.info(f"Client {username} joined the chat")

            # [15]. Broadcast join message tới tất cả clients
            join_msg = Protocol.create_join_message(username)
            # Gửi thông báo join tới tất cả (bao gồm cả người vừa join để đồng bộ hiển thị)
            self.broadcast_message(join_msg)

            # [16]. Gửi user list cho client mới và broadcast danh sách tới toàn bộ clients
            self.send_user_list(username)

            # [17]. Broadcast cập nhật danh sách users tới tất cả clients
            self.broadcast_user_list()

            # Statistics
            colored_print(f"👤 {username} joined the chat (Total: {len(self.clients)})", Colors.GREEN)

            # [13]. Trả về true nếu thêm thành công
            return True

    def remove_client(self, username: str):
        """
        Xóa client khỏi server

        Args:
            username: Username của client cần xóa
        """
        with self.clients_lock:
            if username in self.clients:
                del self.clients[username]
                self.logger.info(f"Client {username} left the chat")

                # Broadcast leave message
                leave_msg = Protocol.create_leave_message(username)
                self.broadcast_message(leave_msg)

                # Broadcast cập nhật danh sách users tới tất cả
                self.broadcast_user_list()

                # Statistics
                colored_print(f"👋 {username} left the chat (Total: {len(self.clients)})", Colors.YELLOW)

    def get_client_list(self) -> List[str]:
        """
        Lấy danh sách tất cả clients online

        Returns:
            List username của clients
        """
        with self.clients_lock:
            return list(self.clients.keys())
        
    """
        [16]. Function dùng để gửi danh sách users online
        + Lấy danh sách users hiện tại
        + Tạo user list message
        + Gửi message tới user
    """
    def send_user_list(self, username: str):
        # [21]. Lấy danh sách users hiện tại
        user_list = self.get_client_list()
        # [22]. Tạo user list message
        user_list_msg = Protocol.create_user_list_message(user_list)
        # [23]. Gửi message tới user
        self.send_message_to_user(username, user_list_msg)

    """
        [17]. Function dùng để broadcast danh sách users online tới tất cả clients
        + Lấy danh sách users hiện tại
        + Tạo user list message
        + Gửi message tới tất cả clients
    """
    def broadcast_user_list(self):
        user_list = self.get_client_list()
        msg = Protocol.create_user_list_message(user_list)
        with self.clients_lock:
            failed_clients = []
            for username, client_handler in self.clients.items():
                try:
                    client_handler.send_message(msg)
                except Exception as e:
                    self.logger.error(f"Failed to send user list to {username}: {e}")
                    failed_clients.append(username)
            for username in failed_clients:
                self.remove_client(username)

    def broadcast_message(self, message: ChatMessage, exclude_user: str = None):
        """
        Broadcast message tới tất cả clients

        Args:
            message: ChatMessage cần broadcast
            exclude_user: Username cần loại trừ (không gửi tới)
        """
        # [27]. Lưu vào history
        self._add_to_history(message)

        # [28]. Broadcast tới tất cả clients
        with self.clients_lock:
            failed_clients = []

            for username, client_handler in self.clients.items():
                # [29]. Kiểm tra exclude_user
                if exclude_user and username == exclude_user:
                    continue # skip user này

                # [30].Vì exclude_user = None cho public message -> gửi tới tất cả clients, bao gồm cả người gửi
                try:
                    # [29] [30]. Gửi message tới từng client -> Kết thúc flow send message public
                    client_handler.send_message(message)
                except Exception as e:
                    self.logger.error(f"Failed to send message to {username}: {e}")
                    failed_clients.append(username)

            # Cleanup failed clients
            for username in failed_clients:
                self.remove_client(username)

        # Statistics
        self.stats['total_messages'] += 1

        # Log message
        self.logger.info(f"Broadcasted message from {message.sender}: {message.content[:50]}...")

    def send_message_to_user(self, username: str, message: ChatMessage) -> bool:
        """
        Gửi message tới một user cụ thể

        Args:
            username: Username của target user
            message: ChatMessage cần gửi

        Returns:
            True nếu gửi thành công, False otherwise
        """
        with self.clients_lock:
            if username not in self.clients:
                return False

            try:
                self.clients[username].send_message(message)
                self.logger.info(f"Sent message to {username}: {message.content[:50]}...")
                return True
            except Exception as e:
                self.logger.error(f"Failed to send message to {username}: {e}")
                self.remove_client(username)
                return False

    def handle_message(self, sender_username: str, message: ChatMessage):
        """
        Xử lý message từ client

        Args:
            sender_username: Username của người gửi
            message: ChatMessage nhận được
        """
        try:
            if message.type == MessageType.PUBLIC:
                # [26]. Public message - broadcast tới tất cả (bao gồm cả người gửi)
                self.broadcast_message(message)
                colored_print(f"📢 {sender_username}: {message.content[:50]}...", Colors.BLUE)

            # [22]. Xử lý private message
            elif message.type == MessageType.PRIVATE:
                # [23]. Kiểm tra recipient có tồn tại không
                if message.recipient:
                    # [24]. Gửi private message tới recipient
                    sent = self.send_message_to_user(message.recipient, message)
                    if sent:
                        colored_print(f"📩 {sender_username} -> {message.recipient}: {message.content[:30]}...", Colors.MAGENTA)
                        # [26]. Gửi lại cho chính người gửi
                        self.send_message_to_user(sender_username, message)
                    else:
                        # User không tồn tại
                        error_msg = Protocol.create_error_message(
                            "SERVER",
                            f"User '{message.recipient}' không tồn tại hoặc đã offline"
                        )
                        self.send_message_to_user(sender_username, error_msg)

            elif message.type == MessageType.LIST_USERS:
                # [20]. Gửi message danh sách users online
                self.send_user_list(sender_username)

            elif message.type == MessageType.LEAVE:
                # Handle LEAVE message - client yêu cầu disconnect
                self.logger.info(f"Client {sender_username} sent LEAVE message")
                colored_print(f"👋 {sender_username} đã gửi yêu cầu rời phòng", Colors.YELLOW)
                
                # Remove client và broadcast notification
                self.remove_client(sender_username)
                
                # Không cần gửi response vì client sẽ đóng kết nối
                return

            else:
                self.logger.warning(f"Unknown message type from {sender_username}: {message.type}")

        except Exception as e:
            self.logger.error(f"Error handling message from {sender_username}: {e}")
            error_msg = Protocol.create_error_message("SERVER", "Lỗi xử lý tin nhắn")
            self.send_message_to_user(sender_username, error_msg)

    def _add_to_history(self, message: ChatMessage):
        """
        Thêm message vào history

        Args:
            message: ChatMessage cần lưu
        """
        self.message_history.append(message)

        # Giới hạn kích thước history
        if len(self.message_history) > self.max_history_size:
            self.message_history = self.message_history[-self.max_history_size:]

    def get_server_stats(self) -> dict:
        """
        Lấy thống kê server

        Returns:
            Dictionary chứa thống kê
        """
        uptime = datetime.now() - self.stats['server_start_time']

        return {
            'uptime': str(uptime),
            'total_connections': self.stats['total_connections'],
            'current_clients': len(self.clients),
            'total_messages': self.stats['total_messages'],
            'message_history_size': len(self.message_history)
        }

    def print_server_stats(self):
        """In thống kê server ra console"""
        stats = self.get_server_stats()
        print(f"\n{Colors.CYAN}{'='*40}{Colors.END}")
        print(f"{Colors.BOLD}SERVER STATISTICS{Colors.END}")
        print(f"{Colors.CYAN}{'='*40}{Colors.END}")
        print(f"Uptime: {stats['uptime']}")
        print(f"Total Connections: {stats['total_connections']}")
        print(f"Current Clients: {stats['current_clients']}")
        print(f"Total Messages: {stats['total_messages']}")
        print(f"Message History: {stats['message_history_size']}")
        print(f"{Colors.CYAN}{'='*40}{Colors.END}\n")

    def shutdown(self):
        """
        Shutdown server một cách graceful
        """
        if not self.running:
            return

        self.running = False
        colored_print("\n🔄 Shutting down server...", Colors.YELLOW)

        # Đóng tất cả client connections
        with self.clients_lock:
            for username, client_handler in list(self.clients.items()):
                try:
                    # Gửi thông báo server shutdown
                    shutdown_msg = ChatMessage(
                        MessageType.NOTIFICATION,
                        "SERVER",
                        "Server đang shutdown. Bạn sẽ bị ngắt kết nối."
                    )
                    client_handler.send_message(shutdown_msg)
                    client_handler.disconnect()
                except Exception:
                    pass

            self.clients.clear()

        # Đóng server socket
        if self.server_socket:
            try:
                self.server_socket.close()
            except Exception:
                pass

        # In thống kê cuối cùng
        self.print_server_stats()

        colored_print("✓ Server shutdown completed!", Colors.GREEN)
        self.logger.info("Server shutdown completed")


def main():
    """
    Entry point cho Chat Server
    """
    import argparse

    parser = argparse.ArgumentParser(description='Multi-User Chat Server')
    
    parser.add_argument('--host', default=Protocol.DEFAULT_HOST,
                       help=f'Server host (default: {Protocol.DEFAULT_HOST})')
    parser.add_argument('--port', type=int, default=Protocol.DEFAULT_PORT,
                       help=f'Server port (default: {Protocol.DEFAULT_PORT})')

    args = parser.parse_args()

    # Tạo và khởi động server
    server = ChatServer(args.host, args.port)

    try:
        server.start()
    except KeyboardInterrupt:
        print("\nReceived interrupt signal...")
    except Exception as e:
        colored_print(f"Server error: {e}", Colors.RED)
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()