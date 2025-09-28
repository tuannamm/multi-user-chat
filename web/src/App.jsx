import React, { useEffect, useMemo, useRef, useState } from 'react'

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8765'

// Message helpers
function parseMessage(raw) {
  try { return JSON.parse(raw) } catch { return null }
}

function now() { return new Date().toLocaleTimeString() }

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
  const listRef = useRef(null)
  useEffect(() => { listRef.current?.scrollTo({ top: listRef.current.scrollHeight }) }, [messages])

  // Open WS connection once
  useEffect(() => {
    const socket = new WebSocket(WS_URL)
    socket.onopen = () => setConnected(true)
    socket.onclose = () => { setConnected(false); setStatus('Disconnected') }
    socket.onerror = (e) => setStatus('WebSocket error')
    socket.onmessage = (evt) => {
      const msg = parseMessage(evt.data)
      if (!msg) return // ignore non-JSON

      switch (msg.type) {
        case 'NOTIFICATION':
          setMessages(m => [...m, { meta: true, text: msg.content, timestamp: msg.timestamp }])
          break
        case 'SUCCESS':
          setMessages(m => [...m, { meta: true, text: msg.content, timestamp: msg.timestamp }])
          break
        case 'ERROR':
          setMessages(m => [...m, { meta: true, error: true, text: msg.content, timestamp: msg.timestamp }])
          break
        case 'JOIN':
        case 'LEAVE':
          setMessages(m => [...m, { meta: true, text: msg.content, timestamp: msg.timestamp }])
          break
        case 'PUBLIC':
          setMessages(m => [...m, { sender: msg.sender, content: msg.content, timestamp: msg.timestamp }])
          break
        case 'PRIVATE':
          setMessages(m => [...m, { sender: msg.sender, content: msg.content, timestamp: msg.timestamp, recipient: msg.recipient, private: true }])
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
    // Server chấp nhận username plain text (gateway sẽ thêm \n)
    ws.send(username.trim())
    setMe(username.trim())
    setStatus('Đã gửi yêu cầu tham gia...')
  }

  const handleSend = (e) => {
    e.preventDefault()
    if (!canSend) return

    const text = input.trim()
    // Kiểm tra private message @username
    if (text.startsWith('@')) {
      const space = text.indexOf(' ')
      if (space > 1) {
        const recipient = text.slice(1, space)
        const content = text.slice(space + 1)
        const msg = { type: 'PRIVATE', sender: me, recipient, content, timestamp: new Date().toISOString() }
        ws.send(JSON.stringify(msg))
      } else {
        // Không có nội dung sau @username -> coi là public
        const msg = { type: 'PUBLIC', sender: me, content: text, timestamp: new Date().toISOString() }
        ws.send(JSON.stringify(msg))
      }
    } else if (text === '/list') {
      const msg = { type: 'LIST_USERS', sender: me, content: '' }
      ws.send(JSON.stringify(msg))
    } else if (text === '/help') {
      setMessages(m => [...m, { meta: true, text: 'Commands: /help, /list, @username message', timestamp: now() }])
    } else {
      const msg = { type: 'PUBLIC', sender: me, content: text, timestamp: new Date().toISOString() }
      ws.send(JSON.stringify(msg))
    }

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
            {messages.map((m, i) => (
              <div key={i} className="msg">
                {m.meta ? (
                  <div className="meta">[{m.timestamp}] {m.text}</div>
                ) : (
                  <>
                    <div className={`sender ${m.private ? 'private' : ''}`}>{m.private ? `${m.sender} -> ${m.recipient}` : m.sender}</div>
                    <div>{m.content}</div>
                    <div className="meta">{m.timestamp}</div>
                  </>
                )}
              </div>
            ))}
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
