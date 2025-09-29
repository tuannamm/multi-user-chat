"""
Chat Client for Multi-User Chat Application
Client chính kết nối tới chat server và xử lý user interface

Author: Nhom Do An VB2
Date: 09/20
"""

import socket      # Thư viện tạo TCP dùng để mở kết nối, gửi/nhận data 
import threading   # Thư viện tạo và quản lý luồng (server xử lý nhiều client cùng lúc)
import sys         # Thư viện quản lý môi trường thực thi của chương trình
import os          # Thư viện thao tác với hệ điều hành (đường dẫn, file, thư mục, biến môi trường,...)
import signal      # Thư viện xử lý tín hiệu hệ thống (SIGINT - Ctrl+C, SIGTERM - terminate,...)
from typing import Optional

# Thêm parent directory vào Python path để import common modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.protocol import MessageType, ChatMessage, Protocol, encode_message, decode_message
from common.utils import (
    setup_logging, Colors, colored_print, print_banner, print_help, 
    clear_screen, parse_command, format_message_display
)


class ChatClient:
    """
    Main Chat Client class
    Xử lý kết nối với server và user interface
    """
    
    def __init__(self, host: str = Protocol.DEFAULT_HOST, port: int = Protocol.DEFAULT_PORT):
        """
        Khởi tạo Chat Client
        
        Args:
            host: Server hostname/IP address
            port: Server port number
        """
        self.host = host
        self.port = port
        self.client_socket = None 
        self.username: Optional[str] = None
        self.connected = False
        self.running = False
        
        # Buffer để lưu partial messages
        """
            Buffer dùng để làm gì?
            Vì TCP là stream-oriented protocol, nên khi nhận data từ socket,
            ta có thể nhận được nhiều message cùng lúc, hoặc chỉ nhận được một phần của message
            Do đó, ta cần một buffer để lưu trữ dữ liệu nhận được, và xử lý từng message một cách chính xác
            Khi nhận data, ta sẽ thêm vào buffer, sau đó kiểm tra xem trong buffer có message hoàn chỉnh nào không
            (dựa vào delimiter). Nếu có, ta sẽ tách message đó ra và xử lý, phần còn lại giữ lại trong buffer
            để chờ nhận thêm data từ socket
            Điều này giúp đảm bảo ta không bỏ lỡ bất kỳ message nào
        """
        self.receive_buffer = "" 

        # Lock để đồng bộ hóa truy cập buffer
        """
            Vì receive thread và main thread có thể cùng truy cập và sửa đổi receive_buffer,
            nên cần một lock để đảm bảo chỉ có một thread được phép truy cập buffer tại một thời điểm
        """
        self.buffer_lock = threading.Lock()
        
        # Đồng bộ hóa quá trình xác thực
        """
            Sử dụng threading.Event để đồng bộ giữa main thread (đang chờ user nhập username)
            và receive thread (nhận phản hồi từ server về việc username có hợp lệ hay không)
            Khi main thread gửi username lên server, nó sẽ chờ event này được set
            Receive thread sẽ set event này khi nhận được phản hồi SUCCESS hoặc ERROR từ server
            Điều này giúp tránh việc main thread phải liên tục kiểm tra trạng thái (busy-waiting)
            và đảm bảo quá trình xác thực diễn ra một cách tuần tự và rõ ràng.
        """
        self.auth_event = threading.Event()
        self.auth_success = False
        
        # Logging setup
        log_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 
                               "logs", "client.log")
        self.logger = setup_logging("ChatClient", "DEBUG", log_file)
        
        # Setup signal handlers
        """
            Thiết lập signal handler để xử lý tín hiệu từ hệ điều hành
            Ví dụ: khi người dùng nhấn Ctrl+C (SIGINT) hoặc hệ thống gửi tín hiệu terminate (SIGTERM)
            Đảm bảo rằng khi nhận được các tín hiệu này, client sẽ ngắt kết nối một cách
            graceful (gửi leave message tới server, đóng socket, dọn dẹp tài nguyên,...)
            Thay vì bị terminate đột ngột
        """
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """
        Signal handler cho graceful shutdown
        """
        self.logger.info(f"Received signal {signum}, disconnecting...")
        self.disconnect()
    
    """ 
        [1]. Function dùng để kết nối tới chat server và khởi tạo receive thread
        + Trả về True nếu kết nối thành công, False otherwise
    """
    def connect(self) -> bool:
        try:
            # Tạo socket
            """
            socket.AF_INET: Sử dụng IPv4
            socket.SOCK_STREAM: Sử dụng TCP
            """
            self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            # [2] Kết nối tới server (host, port) bằng TCP
            self.client_socket.connect((self.host, self.port))
            
            self.connected = True
            self.running = True
            
            self.logger.info(f"Connected to server {self.host}:{self.port}")
            
            # Bắt đầu receive thread
            receive_thread = threading.Thread(target=self._receive_messages, name="ReceiveThread")
            # Đánh dấu thread là daemon để nó tự động kết thúc khi main thread kết thúc
            receive_thread.daemon = True
            receive_thread.start()
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error connecting to server: {e}")
            colored_print(f"✗ Không thể kết nối tới server {self.host}:{self.port}", Colors.RED)
            colored_print(f"  Lỗi: {e}", Colors.RED)
            return False
    
    """
        [7]. Authenticate với server bằng username
        + Trả về True nếu authentication thành công, False otherwise
    """
    def _authenticate(self) -> bool:
        try:
            # Nhập username và gửi lên server, chờ tín hiệu từ receive thread
            while True:
                try:
                    print(f"\n{Colors.CYAN}Nhập username của bạn: {Colors.END}", end="")
                    username = input().strip()
                    
                    # [8]. Validate username locally trước
                    is_valid, error_msg = Protocol.validate_username(username)
                    if not is_valid:
                        colored_print(f"✗ {error_msg}", Colors.RED)
                        continue
                    
                    # Reset trạng thái auth và gửi username tới server
                    self.auth_event.clear()
                    self.auth_success = False

                    # [9]. Gửi username đã nhập tới server
                    self.client_socket.sendall(f"{username}\n".encode('utf-8'))
                    
                    # Chờ receive thread xác nhận (SUCCESS/ERROR)
                    waited = self.auth_event.wait(timeout=10)  # 10 giây timeout
                    if not waited:
                        colored_print("✗ Timeout chờ phản hồi từ server", Colors.RED)
                        return False
                    
                    if self.auth_success:
                        self.username = username
                        return True
                    else:
                        # Server đã phản hồi lỗi (ví dụ: username trùng)
                        colored_print(f"✗ Username '{username}' đã được sử dụng hoặc không hợp lệ. Vui lòng thử lại.", Colors.RED)
                        continue
                    
                except KeyboardInterrupt:
                    colored_print("\n✗ Authentication bị hủy", Colors.YELLOW)
                    return False
                except Exception as e:
                    colored_print(f"✗ Lỗi authentication: {e}", Colors.RED)
                    return False
                    
        except Exception as e:
            self.logger.error(f"Authentication error: {e}")
            return False
    
    def _receive_messages(self):
        """
        Thread nhận messages từ server
        """
        while self.running and self.connected:
            try:
                # Nhận data từ server
                raw_data = self.client_socket.recv(Protocol.BUFFER_SIZE)
                
                if not raw_data:
                    # Server closed connection
                    self.logger.info("Server closed connection")
                    colored_print("\n⚠️  Server đã đóng kết nối", Colors.YELLOW)
                    self.connected = False
                    break
                
                # Decode data
                data_str = raw_data.decode('utf-8')
                
                # Add to buffer
                with self.buffer_lock:
                    self.receive_buffer += data_str
                    
                    # Process complete messages
                    while Protocol.MESSAGE_DELIMITER in self.receive_buffer:
                        message_str, self.receive_buffer = self.receive_buffer.split(Protocol.MESSAGE_DELIMITER, 1)
                        message_str = message_str.strip()
                        
                        if message_str:
                            self._process_received_message(message_str)
                
            except socket.error as e:
                if self.running:
                    self.logger.error(f"Socket error receiving: {e}")
                    colored_print(f"\n⚠️  Lỗi kết nối: {e}", Colors.RED)
                break
            except Exception as e:
                self.logger.error(f"Error receiving message: {e}")
                break
    
    def _process_received_message(self, message_str: str):
        """
        Process message nhận từ server
        
        Args:
            message_str: Raw message string từ server
        """
        try:
            # Parse message
            message = ChatMessage.from_json(message_str)
            
            # Log received message
            self.logger.debug(f"Received: {message.type.value} from {message.sender}")
            
            # Handle different message types
            if message.type == MessageType.NOTIFICATION:
                colored_print(f"ℹ️  {message.content}", Colors.CYAN)

            # [18]. Sau khi client tham gia phòng thành công 
            # thì client sẽ nhận được message (hàm _receive_messages) với status là SUCCESS qua TCP
            # thì sẽ set cho cho main thread biết là auth thành công
            # main thread sẽ dừng chờ ở auth_event.wait() và khi được set thì sẽ tiếp tục chạy
            # và kiểm tra biến auth_success để biết là auth có thành công hay không
            # Nếu thành công thì gán self.username và return True
            # Nếu không thành công (nhận được ERROR message) thì sẽ in lỗi và yêu cầu nhập lại username
            # end of PHASE 1
            elif message.type == MessageType.SUCCESS:
                colored_print(f"✓ {message.content}", Colors.GREEN)
                if self.username is None:
                    self.auth_success = True
                    self.auth_event.set()
                
            elif message.type == MessageType.ERROR:
                colored_print(f"✗ {message.content}", Colors.RED)
                # Nếu đang trong giai đoạn auth (chưa có username) thì coi là auth fail
                if self.username is None:
                    self.auth_success = False
                    self.auth_event.set()
                
            elif message.type == MessageType.JOIN:
                colored_print(f"👋 {message.content}", Colors.GREEN)
                
            elif message.type == MessageType.LEAVE:
                colored_print(f"👋 {message.content}", Colors.YELLOW)
                
            elif message.type == MessageType.PUBLIC:
                # Public message
                formatted_msg = format_message_display(
                    message.sender, message.content, message.timestamp
                )
                print(formatted_msg)
                
            elif message.type == MessageType.PRIVATE:
                # Private message
                formatted_msg = format_message_display(
                    message.sender, message.content, message.timestamp, 
                    is_private=True, recipient=message.recipient
                )
                print(formatted_msg)
                
            elif message.type == MessageType.USER_LIST:
                # User list
                colored_print(f"👥 {message.content}", Colors.BLUE)
                
            else:
                # Unknown message type
                print(f"[{message.timestamp}] {message.sender}: {message.content}")
                
        except Exception as e:
            self.logger.error(f"Error processing received message: {e}")
            print(f"Raw message: {message_str}")
    
    def send_message(self, message: ChatMessage):
        """
        Gửi message tới server
        
        Args:
            message: ChatMessage cần gửi
        """
        try:
            encoded_data = encode_message(message)
            # [22]. Gửi message đã encode tới server qua TCP
            # [33]. Gửi leave message tới server
            self.client_socket.sendall(encoded_data)
            
            self.logger.debug(f"Sent: {message.type.value} - {message.content[:50]}...")
            
        except Exception as e:
            self.logger.error(f"Error sending message: {e}")
            colored_print(f"✗ Lỗi gửi tin nhắn: {e}", Colors.RED)
    
    """
        PHASE 2: Bắt đầu từ đây
        [19]. Function dùng để xử lý input từ user và gửi message tương ứng tới server
        + Hỗ trợ các lệnh: /help, /list, /quit, /exit, /clear, /message
        + Hỗ trợ gửi public và private message
        + Validate input và in lỗi nếu không hợp lệ
        + Gọi Protocol.create_xxx_message() để tạo ChatMessage object
        + Gọi self.send_message() để gửi message tới server
    """
    def handle_user_input(self, user_input: str):
        if not user_input.strip():
            return
        # [20]. Parse command và args
        command, args = parse_command(user_input)
        
        if command == "help":
            print_help()
            
        elif command == "list":
            # Request user list
            list_msg = ChatMessage(MessageType.LIST_USERS, self.username, "")
            self.send_message(list_msg)
            
        elif command in ["quit", "exit"]:
            self.disconnect()
            
        elif command == "clear":
            clear_screen()
            
        elif command == "message":
            # Regular message
            content = args[0] if args else ""
            
            # Validate message content
            is_valid, error_msg = Protocol.validate_message_content(content)
            if not is_valid:
                colored_print(f"✗ {error_msg}", Colors.RED)
                return
            
            # Kiểm tra xem có phải private message không -> [19]. Bắt đầu flow gửi private message
            is_private, recipient, actual_content = Protocol.is_private_message(content)
            
            if is_private:
                # [20]. Bắt đầu flow gửi private message
                private_msg = Protocol.create_private_message(self.username, recipient, actual_content)
                # [21]. Gửi private message tới server
                self.send_message(private_msg)
            else:
                # [21]. Public message cho toàn bộ clients trong phòng chat    
                public_msg = Protocol.create_public_message(self.username, content)
                # [22]. Gửi public message tới server
                self.send_message(public_msg)
        
        else:
            colored_print(f"✗ Unknown command: /{command}", Colors.RED)
            colored_print("Type /help để xem danh sách lệnh", Colors.YELLOW)
    
    def run(self):
        """
        Main method chạy chat client
        """
        # Clear screen và in banner
        clear_screen()
        print_banner("MULTI-USER CHAT CLIENT")
        
        # Kết nối tới server
        colored_print(f"🔄 Đang kết nối tới server {self.host}:{self.port}...", Colors.YELLOW)
        
        if not self.connect():
            return
        
        colored_print(f"✓ Đã kết nối tới server thành công!", Colors.GREEN)
        
        # Authentication
        colored_print(f"🔐 Đang xác thực...", Colors.YELLOW)
        
        # Đợi một chút để nhận welcome message
        threading.Event().wait(1.0)
        
        if not self._authenticate():
            self.disconnect()
            return
        
        colored_print(f"✓ Xác thực thành công! Welcome {self.username}!", Colors.GREEN)
        print(f"{Colors.BLUE}{'='*60}{Colors.END}")
        colored_print("Type /help để xem danh sách lệnh", Colors.CYAN)
        print(f"{Colors.BLUE}{'='*60}{Colors.END}\n")
        
        # Main input loop
        try:
            while self.running and self.connected:
                try:
                    user_input = input(f"{Colors.BOLD}{self.username}>{Colors.END} ")
                    self.handle_user_input(user_input)
                    
                except KeyboardInterrupt:
                    print("\n")
                    colored_print("👋 Đang thoát chat...", Colors.YELLOW)
                    break
                except EOFError:
                    break
                    
        except Exception as e:
            colored_print(f"✗ Lỗi runtime: {e}", Colors.RED)
            self.logger.error(f"Runtime error: {e}")
        
        finally:
            self.disconnect()
    
    # [31]. Function dùng để ngắt kết nối khỏi server một cách graceful
    def disconnect(self):
        """
        Disconnect khỏi server một cách graceful
        """
        if not self.running:
            return
            
        self.running = False # Đánh dấu client không chạy nữa
        self.connected = False # Đánh dấu client không còn kết nối
        
        try:
            # Gửi leave message nếu còn kết nối
            if self.client_socket and self.username:
                # [32]. Tạo leave message
                leave_msg = Protocol.create_leave_message(self.username)
                # [33]. Gửi leave message tới server
                self.send_message(leave_msg)
            
            # Close socket
            if self.client_socket:
                self.client_socket.close()
            
            colored_print("✓ Đã ngắt kết nối thành công!", Colors.GREEN)
            self.logger.info("Client disconnected")
            
        except Exception as e:
            self.logger.error(f"Error disconnecting: {e}")
    
    def is_connected(self) -> bool:
        """
        Kiểm tra trạng thái kết nối
        
        Returns:
            True nếu còn kết nối, False otherwise
        """
        return self.connected and self.running


def main():
    """
    Entry point cho Chat Client
    """
    import argparse
    
    # Thiết lập argparse để lấy host và port từ command line
    """
        vd: python client.py --host 127.0.0.1 --port 8080
        -> host = 127.0.0.1
        -> port = 8080
    """
    parser = argparse.ArgumentParser(description='Multi-User Chat Client')
    parser.add_argument('--host', default=Protocol.DEFAULT_HOST,
                       help=f'Server host (default: {Protocol.DEFAULT_HOST})')
    parser.add_argument('--port', type=int, default=Protocol.DEFAULT_PORT,
                       help=f'Server port (default: {Protocol.DEFAULT_PORT})')
    
    # Parse arguments
    args = parser.parse_args()
    
    # Tạo và chạy client
    client = ChatClient(args.host, args.port)
    
    try:
        client.run()
    except Exception as e:
        colored_print(f"Client error: {e}", Colors.RED)
    finally:
        print("\n👋 Goodbye!")


if __name__ == "__main__":
    main()