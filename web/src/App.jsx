import React, { useEffect, useRef, useState } from 'react'

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8765'

// Message helpers
function parseMessage(raw) {
    try { return JSON.parse(raw) } catch { return null }
}

function now() { return new Date().toLocaleTimeString('vi-VN') }

// --- Component phụ: Hàng tin nhắn (Đảm bảo logic căn lề) ---
const MessageRow = ({ msg, isMe }) => {
    // Xác định lớp CSS để căn lề
    const rowClass = isMe ? 'current-user-row' : 'other-user-row';
    const bubbleClass = msg.private ? 'private' : '';

    // Tên người nhận (chỉ hiển thị khi là tin nhắn private của mình)
    const recipientInfo = msg.private ? ` -> ${msg.recipient}` : '';

    // Nội dung tin nhắn
    const content = (
        <div className={`message-bubble ${bubbleClass}`}>
            {/* Tag TIN NHẮN RIÊNG TƯ */}
            {msg.private && <div className="private-tag">TIN NHẮN RIÊNG TƯ {recipientInfo}</div>}
            {/* Nội dung tin nhắn (đã có Emoji) */}
            <div>{msg.content}</div>
        </div>
    );

    // Thông tin người gửi (sender-info)
    const senderInfo = (
        <div className="sender-info">
            <span className="sender-name">{msg.sender}</span>
        </div>
    );

    return (
  <div className={`msg ${rowClass}`}>
    {content}
  </div>
);
};
// --- Kết thúc Component phụ ---


export default function App() {
    const [ws, setWs] = useState(null)
    const [connected, setConnected] = useState(false)
    const [username, setUsername] = useState('')
    const [me, setMe] = useState('')
    const [users, setUsers] = useState([])
    const [messages, setMessages] = useState([])
    const [input, setInput] = useState('')
    const [status, setStatus] = useState('')

    // Auto scroll
    const listRef = useRef(null);

useEffect(() => {
  const el = listRef.current;
  if (!el) return;

  // Cập nhật sau mỗi lần render
  requestAnimationFrame(() => {
    el.scrollTo({
      top: el.scrollHeight,
      behavior: 'smooth'
    });
  });
}, [messages]);


    // Open WS connection once
    useEffect(() => {
        const socket = new WebSocket(WS_URL)
        socket.onopen = () => setConnected(true)
        socket.onclose = () => { setConnected(false); setStatus('Mất kết nối') }
        socket.onerror = (e) => setStatus('Lỗi WebSocket')
        socket.onmessage = (evt) => {
            const msg = parseMessage(evt.data)

            // Nếu Server gửi tin nhắn không phải JSON, bỏ qua (ví dụ: thông báo JOIN/LEAVE cũ)
            if (!msg) {
                // Đây là lỗi, nhưng để tương thích với Server cũ, ta vẫn hiện thị
                setMessages(m => [...m, { meta: true, text: evt.data, timestamp: now() }]);
                return;
            }

            switch (msg.type) {
                case 'NOTIFICATION':
                case 'SUCCESS':
                case 'ERROR':
                case 'JOIN':
                case 'LEAVE':
                    setMessages(m => [...m, { meta: true, error: msg.type === 'ERROR', text: msg.content, timestamp: now() }])
                    break
                case 'PUBLIC':
                    setMessages(m => [...m, { sender: msg.sender, content: msg.content, timestamp: now() }])
                    break
                case 'PRIVATE':
                    setMessages(m => [...m, { sender: msg.sender, content: msg.content, timestamp: now(), recipient: msg.recipient, private: true }])
                    break
                case 'USER_LIST':
                    setUsers(msg.users || [])
                    break
                default:
                    // Unknown types
                    break
            }
        }

        setWs(socket)
        return () => socket.close()
    }, [])

    const canJoin = connected && !me && username.trim().length > 0
    const canSend = connected && !!me && input.trim().length > 0

    const handleJoin = (e) => {
        e.preventDefault()
        if (!canJoin) return

        // Gửi username dưới dạng plain text cho Server
        ws.send(username.trim())
        setMe(username.trim())
        setStatus('Đã gửi yêu cầu tham gia...')
    }

    const handleSend = (e) => {
        e.preventDefault()
        if (!canSend) return

        const text = input.trim()
        let msg;

        // Kiểm tra private message @username
        if (text.startsWith('@')) {
            const space = text.indexOf(' ')
            if (space > 1) {
                const recipient = text.slice(1, space).trim()
                const content = text.slice(space + 1).trim()
                msg = { type: 'PRIVATE', sender: me, recipient, content, timestamp: new Date().toISOString() }
            } else {
                // Không có nội dung sau @username -> coi là public
                msg = { type: 'PUBLIC', sender: me, content: text, timestamp: new Date().toISOString() }
            }
        } else if (text === '/list') {
            msg = { type: 'LIST_USERS', sender: me, content: '' }
            setStatus('Đã gửi yêu cầu cập nhật danh sách.')
        } else if (text === '/help') {
            setMessages(m => [...m, { meta: true, text: 'Lệnh chat: /help, /list, @username tin_nhắn', timestamp: now() }])
            setInput('')
            return; // Ngăn không gửi đi
        } else {
            msg = { type: 'PUBLIC', sender: me, content: text, timestamp: new Date().toISOString() }
        }

        // Gửi thông điệp JSON
        ws.send(JSON.stringify(msg))

        setInput('')
    }

    if (!connected) {
        return (
            <div className="app"><div className="login">
                <h1>Multi-User Chat</h1>
                <p className="status">Đang kết nối tới Gateway: {WS_URL}...</p>
            </div></div>
        )
    }

    if (!me) {
        return (
            <div className="app">
                <div className="login">
                    <h1>Tham gia Chat Room</h1>
                    <form onSubmit={handleJoin}>
                        <input className="input" placeholder="Nhập username (không chứa khoảng trắng)" value={username} onChange={e => setUsername(e.target.value)} />
                        <div style={{ height: 12 }} />
                        <button className="button" disabled={!canJoin}>Tham gia</button>
                    </form>
                    <div className="status">{status}</div>
                </div>
            </div>
        )
    }

    return (
        <div className="app">
            <div className="chat">
                <aside className="sidebar">
                    <h3>Users online</h3>
                    <div className="user me">{me} (you)</div>
                    {users.filter(u => u !== me).map(u => (
                        <div key={u} className="user">{u}</div>
                    ))}
                </aside>
                <main className="main">
                    <div className="messages" ref={listRef}>
                        {messages.map((m, i) => {
                            // Tin nhắn hệ thống/thông báo
                            if (m.meta) {
                                return (
                                    <div key={i} className={`msg meta-row ${m.error ? 'error' : ''}`}>
                                        [{m.timestamp}] {m.text}
                                    </div>
                                );
                            }

                            // Tin nhắn CHAT (Công khai hoặc Riêng tư)
                            const isMe = m.sender === me;

                            return (
                                // Đây là container chứa toàn bộ hàng tin nhắn + thời gian
                                <div key={i} className="message-group">
                                    {/* Hiển thị thông tin người gửi/thời gian trên tin nhắn của người khác */}
                                    {!isMe && <div className="msg meta-row sender">{m.sender} - {m.timestamp}</div>}

                                    {/* Component phụ xử lý căn lề và bong bóng */}
                                    <MessageRow msg={m} isMe={isMe} key={`row-${i}`} />

                                    {/* HIỂN THỊ THỜI GIAN CỦA TÔI (CẦN CĂN PHẢI) */}
                                    {isMe && (
                                        <div className={`msg meta-row current-user-row`}>
                                            <div className="time-info">{m.timestamp}</div>
                                        </div>
                                    )}
                                </div>
                            );
                        })}
                    </div>
                    <form className="input-row" onSubmit={handleSend}>
                        <input className="input" value={input} onChange={e => setInput(e.target.value)} placeholder="Nhập tin nhắn... (@username tin_nhắn để gửi private)" />
                        <button className="button" disabled={!canSend}>Gửi</button>
                    </form>
                </main>
            </div>
        </div>
    )
}
