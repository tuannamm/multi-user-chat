"""
WebSocket Gateway cho Multi-User Chat Application
Bridge giữa WebSocket (trình duyệt) và Chat Server TCP hiện có.

Mỗi kết nối WebSocket tương ứng 1 TCP socket tới ChatServer.
- WS -> TCP: chuyển nguyên text frame, thêm delimiter '\n'
- TCP -> WS: đọc từng dòng (delimited by '\n'), gửi text frame

Chạy:
  python3 src/gateway/ws_gateway.py --host 0.0.0.0 --port 8765 --chat-host localhost --chat-port 8888

Yêu cầu: websockets (pip install -r requirements.txt)
"""

import asyncio
import os
import argparse
import socket
from typing import Optional

import websockets

# Constants
MESSAGE_DELIMITER = "\n"


class TCPPipe:
    """Quản lý TCP kết nối tới ChatServer và pipe dữ liệu với WS"""
    def __init__(self, chat_host: str, chat_port: int):
        self.chat_host = chat_host
        self.chat_port = chat_port
        self.reader: Optional[asyncio.StreamReader] = None
        self.writer: Optional[asyncio.StreamWriter] = None

    async def connect(self):
        self.reader, self.writer = await asyncio.open_connection(self.chat_host, self.chat_port)

    async def send_line(self, text: str):
        if not self.writer:
            raise RuntimeError("TCP writer not initialized")
        data = (text + MESSAGE_DELIMITER).encode("utf-8")
        self.writer.write(data)
        await self.writer.drain()

    async def recv_line(self) -> Optional[str]:
        if not self.reader:
            raise RuntimeError("TCP reader not initialized")
        try:
            data = await self.reader.readuntil(MESSAGE_DELIMITER.encode("utf-8"))
            return data.decode("utf-8").strip()
        except asyncio.IncompleteReadError:
            return None
        except Exception:
            return None

    async def close(self):
        try:
            if self.writer:
                self.writer.close()
                await self.writer.wait_closed()
        except Exception:
            pass


async def handle_ws_connection(websocket: websockets.WebSocketServerProtocol, path: str, chat_host: str, chat_port: int):
    """
    Mỗi WebSocket connection sẽ mở một TCP connection tới ChatServer,
    sau đó forward dữ liệu 2 chiều.
    """
    tcp = TCPPipe(chat_host, chat_port)
    await tcp.connect()

    async def ws_to_tcp():
        async for message in websocket:
            # message là text frame JSON hoặc username plain text
            await tcp.send_line(message)

    async def tcp_to_ws():
        while True:
            line = await tcp.recv_line()
            if line is None:
                break
            await websocket.send(line)

    try:
        await asyncio.gather(ws_to_tcp(), tcp_to_ws())
    except websockets.ConnectionClosed:
        pass
    finally:
        await tcp.close()


async def main_async(host: str, port: int, chat_host: str, chat_port: int):
    async def handler(ws, path):
        return await handle_ws_connection(ws, path, chat_host, chat_port)

    print(f"[WS-Gateway] Listening on ws://{host}:{port} -> TCP {chat_host}:{chat_port}")
    async with websockets.serve(handler, host, port, ping_interval=20, ping_timeout=20):
        await asyncio.Future()  # run forever


def main():
    parser = argparse.ArgumentParser(description="WebSocket Gateway for Multi-User Chat")
    parser.add_argument("--host", default=os.getenv("WS_HOST", "0.0.0.0"), help="WebSocket bind host")
    parser.add_argument("--port", type=int, default=int(os.getenv("WS_PORT", "8765")), help="WebSocket bind port")
    parser.add_argument("--chat-host", default=os.getenv("CHAT_HOST", "localhost"), help="Chat server host")
    parser.add_argument("--chat-port", type=int, default=int(os.getenv("CHAT_PORT", "8888")), help="Chat server port")

    args = parser.parse_args()

    try:
        asyncio.run(main_async(args.host, args.port, args.chat_host, args.chat_port))
    except KeyboardInterrupt:
        print("\n[WS-Gateway] Shutting down...")


if __name__ == "__main__":
    main()
