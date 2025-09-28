# Multi-User Chat TCP Communication Flow

## Mô tả tổng quan
Flow chart này mô tả quá trình giao tiếp TCP giữa Client và Server trong hệ thống Multi-User Chat, bao gồm:
- Kết nối và xác thực
- Gửi/nhận tin nhắn
- Quản lý kết nối

## Flow Chart

```mermaid
sequenceDiagram
    participant Client as Chat Client
    participant Server as Chat Server  
    participant Handler as Client Handler
    participant Other as Other Clients

    Note over Client,Server: === PHASE 1: Connection & Authentication ===
    
    Client->>Client: 1. ChatClient.connect()<br/>socket.socket() + connect()
    Client->>Server: 2. TCP connect(host, port)
    Server->>Server: 3. ChatServer._accept_connections()<br/>server_socket.accept()
    Server->>Handler: 4. ClientHandler.__init__()<br/>create new handler instance
    Server->>Handler: 5. threading.Thread(target=handler.handle)
    
    Handler->>Client: 6. ClientHandler._authenticate()<br/>send WELCOME ChatMessage
    Note over Handler,Client: "Vui lòng nhập username..."
    
    Client->>Client: 7. ChatClient._authenticate()<br/>input().strip()
    Client->>Client: 8. Protocol.validate_username()<br/>check locally
    Client->>Handler: 9. socket.sendall(username + "\n")
    
    Handler->>Handler: 10. Protocol.validate_username()<br/>server-side validation
    Handler->>Server: 11. ChatServer.add_client(username, handler)
    
    alt Username Available
        Server->>Server: 12. clients[username] = handler<br/>add to dict with lock
        Server->>Handler: 13. return True from add_client()
        Handler->>Client: 14. ClientHandler.send_message()<br/>SUCCESS ChatMessage
        Handler->>Other: 15. ChatServer.broadcast_message()<br/>Protocol.create_join_message()
        Handler->>Client: 16. ChatServer.send_user_list()<br/>Protocol.create_user_list_message()
        Handler->>Other: 17. ChatServer.broadcast_user_list()<br/>to all clients
        Client->>Client: 18. auth_success = True<br/>auth_event.set()
    else Username Taken
        Server->>Handler: 12. return False from add_client()
        Handler->>Client: 13. send_message(ERROR)<br/>Protocol.create_error_message()
        Note over Client,Handler: Loop back to step 7 in _authenticate()
    end

    Note over Client,Server: === PHASE 2: Message Communication ===
    
    loop Message Loop - ChatClient.run() main input loop
        alt Public Message
            Client->>Client: 19. ChatClient.handle_user_input()<br/>parse user input
            Client->>Client: 20. parse_command()<br/>from common.utils
            Client->>Client: 21. Protocol.create_public_message()<br/>create ChatMessage
            Client->>Handler: 22. ChatClient.send_message()<br/>encode_message() + sendall()
            Handler->>Handler: 23. ClientHandler._receive_messages()<br/>recv() + buffer management
            Handler->>Handler: 24. while MESSAGE_DELIMITER in buffer<br/>split complete messages
            Handler->>Handler: 25. ClientHandler._process_message()<br/>ChatMessage.from_json()
            Handler->>Server: 26. ChatServer.handle_message()<br/>MessageType.PUBLIC
            Server->>Server: 27. ChatServer._add_to_history()<br/>append to message_history
            Server->>Handler: 28. ChatServer.broadcast_message()<br/>to all clients in dict
            Handler->>Other: 29. ClientHandler.send_message()<br/>for each client
            Handler->>Client: 30. echo back to sender too
            
        else Private Message  
            Client->>Client: 19. Protocol.is_private_message()<br/>detect @username format
            Client->>Client: 20. Protocol.create_private_message()<br/>with recipient
            Client->>Handler: 21. ChatClient.send_message()
            Handler->>Server: 22. ChatServer.handle_message()<br/>MessageType.PRIVATE
            Server->>Server: 23. check if recipient in clients dict
            alt Recipient Found
                Server->>Handler: 24. ChatServer.send_message_to_user()<br/>to recipient
                Handler->>Other: 25. ClientHandler.send_message()<br/>to target client
                Handler->>Client: 26. echo back to sender
            else Recipient Not Found
                Handler->>Client: 24. send_message(ERROR)<br/>"User not found"
            end
            
        else List Users
            Client->>Handler: 19. send LIST_USERS ChatMessage
            Handler->>Server: 20. ChatServer.handle_message()<br/>MessageType.LIST_USERS
            Server->>Server: 21. ChatServer.get_client_list()<br/>return list(clients.keys())
            Server->>Handler: 22. ChatServer.send_user_list()<br/>create_user_list_message()
            Handler->>Client: 23. ClientHandler.send_message()<br/>USER_LIST ChatMessage
            
        else Command (help, quit, etc.)
            Client->>Client: 19. handle locally in<br/>ChatClient.handle_user_input()
        end
    end

    Note over Client,Server: === PHASE 3: Disconnection ===
    
    alt Graceful Disconnect
        Client->>Client: 31. ChatClient.disconnect()<br/>running = False
        Client->>Client: 32. Protocol.create_leave_message()<br/>create LEAVE ChatMessage
        Client->>Handler: 33. ChatClient.send_message()<br/>send LEAVE to server
        Handler->>Server: 34. ChatServer.remove_client()<br/>del clients[username]
        Server->>Other: 35. ChatServer.broadcast_message()<br/>LEAVE notification
        Server->>Other: 36. ChatServer.broadcast_user_list()<br/>updated list
        Client->>Client: 37. socket.close()<br/>cleanup connection
        Handler->>Handler: 38. ClientHandler.disconnect()<br/>cleanup and exit thread
        
    else Connection Lost
        Handler->>Handler: 31. recv() returns b'' in<br/>ClientHandler._receive_messages()
        Handler->>Server: 32. ChatServer.remove_client()<br/>automatic cleanup
        Server->>Other: 33. broadcast_message(LEAVE)<br/>notify others
        Server->>Other: 34. broadcast_user_list()<br/>update user list
        Handler->>Handler: 35. ClientHandler.disconnect()<br/>exit thread
        
    else Server Shutdown
        Server->>Handler: 31. ChatServer.shutdown()<br/>send NOTIFICATION to all
        Server->>Handler: 32. close all client_socket<br/>in shutdown() loop
        Handler->>Client: 33. connection closed<br/>socket error
        Client->>Client: 34. detect in _receive_messages()<br/>handle socket.error
        Client->>Client: 35. ChatClient.disconnect()<br/>cleanup and exit
    end
```

## Key Functions và Methods với Source Code Mapping

### Client Side (ChatClient) - src/client/chat_client.py
1. **ChatClient.connect()** - Tạo TCP connection tới server (line ~93)
2. **ChatClient._authenticate()** - Xác thực username với server (line ~120)
3. **ChatClient._receive_messages()** - Thread nhận message từ server (line ~178)
4. **ChatClient._process_received_message()** - Xử lý message nhận được (line ~218)
5. **ChatClient.send_message()** - Gửi message tới server (line ~283)
6. **ChatClient.handle_user_input()** - Xử lý input từ user (line ~298)
7. **ChatClient.run()** - Main method chạy client (line ~359)
8. **ChatClient.disconnect()** - Ngắt kết nối graceful (line ~409)

### Server Side (ChatServer) - src/server/chat_server.py
1. **ChatServer.start()** - Khởi động server, bind và listen (line ~63)
2. **ChatServer._accept_connections()** - Chấp nhận client connections (line ~90)
3. **ChatServer.add_client()** - Thêm client vào danh sách (line ~114)
4. **ChatServer.remove_client()** - Xóa client khỏi danh sách (line ~140)
5. **ChatServer.get_client_list()** - Lấy danh sách clients (line ~158)
6. **ChatServer.send_user_list()** - Gửi user list cho client (line ~167)
7. **ChatServer.broadcast_user_list()** - Broadcast user list (line ~175)
8. **ChatServer.broadcast_message()** - Broadcast message tới tất cả clients (line ~189)
9. **ChatServer.send_message_to_user()** - Gửi message tới client cụ thể (line ~224)
10. **ChatServer.handle_message()** - Xử lý message từ client (line ~245)
11. **ChatServer.shutdown()** - Graceful server shutdown (line ~376)

### Client Handler (ClientHandler) - src/server/client_handler.py
1. **ClientHandler.handle()** - Main loop xử lý client connection (line ~51)
2. **ClientHandler._authenticate()** - Xác thực client (line ~68)
3. **ClientHandler._receive_messages()** - Nhận message từ client (line ~131)
4. **ClientHandler._process_message()** - Xử lý message từ client (line ~164)
5. **ClientHandler.send_message()** - Gửi message tới client (line ~194)
6. **ClientHandler.disconnect()** - Ngắt kết nối client (line ~211)

### Protocol Functions (Protocol) - src/common/protocol.py
1. **Protocol.validate_username()** - Validate username (line ~290)
2. **Protocol.validate_message_content()** - Validate message content (line ~309)
3. **Protocol.is_private_message()** - Check private message format (line ~260)
4. **Protocol.create_join_message()** - Tạo JOIN message (line ~147)
5. **Protocol.create_leave_message()** - Tạo LEAVE message (line ~161)
6. **Protocol.create_public_message()** - Tạo PUBLIC message (line ~175)
7. **Protocol.create_private_message()** - Tạo PRIVATE message (line ~188)
8. **Protocol.create_error_message()** - Tạo ERROR message (line ~203)
9. **Protocol.create_user_list_message()** - Tạo USER_LIST message (line ~217)
10. **encode_message()** - Encode message to bytes (line ~324)
11. **decode_message()** - Decode bytes to message (line ~337)

### Utility Functions - src/common/utils.py
1. **parse_command()** - Parse user input commands
2. **format_message_display()** - Format message for display
3. **setup_logging()** - Setup logging configuration
4. **colored_print()** - Print colored console output

## Message Protocol
- **Format**: JSON + delimiter ("\n")
- **Buffer Management**: Sử dụng receive_buffer để xử lý partial messages
- **Thread Safety**: Sử dụng locks để đồng bộ buffer access
- **Message Types**: JOIN, LEAVE, PUBLIC, PRIVATE, LIST_USERS, USER_LIST, ERROR, SUCCESS, NOTIFICATION

## Connection Management
- **TCP persistent connection** cho mỗi client
- **Multi-threading**: Mỗi client có 1 thread riêng trên server
- **Graceful shutdown**: Proper cleanup khi disconnect
- **Error handling**: Tự động remove failed clients
