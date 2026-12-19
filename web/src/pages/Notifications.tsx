import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listNotes, markRead, safeLink, type Notes } from '../services/notifications'

export default function Notifications() {
  const [data, setData] = useState<Notes | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [perm, setPerm] = useState('Notification' in window ? Notification.permission : 'denied')
  useEffect(() => { listNotes().then(setData).catch((e: Error) => setError(e.message)) }, [])

  const readAll = () => markRead({ all: true }).then(setData).catch((e: Error) => setError(e.message))
  return (
    <main>
      <h1>Notifications</h1>
      {error && <p className="error" role="alert">{error}</p>}
      {data && data.notifications.length === 0 && <p className="muted">Nothing yet. We'll tell you when a video is read, and before a festival or an event on your calendar.</p>}
      {data && data.unread > 0 && <button className="btn btn-quiet" onClick={readAll}>Mark all as read</button>}
      <ul className="notes">
        {data?.notifications.map((n) => (
          <li key={n.id}>
            {safeLink(n.link) ? (
              <Link to={n.link} className={n.read ? '' : 'unread'} onClick={() => !n.read && void markRead({ ids: [n.id] })}>
                <strong>{n.title}</strong><span className="muted">{n.body}</span>
              </Link>
            ) : <div><strong>{n.title}</strong></div>}
          </li>
        ))}
      </ul>
      {'Notification' in window && perm === 'default' && (
        <p><button className="btn btn-quiet" onClick={() => void Notification.requestPermission().then(setPerm)}>Also show alerts on this device while Andaaz is open</button></p>
      )}
      <p className="muted">Reminders for festivals and your calendar are set up on the <Link to="/calendar">Calendar page</Link>.</p>
    </main>
  )
}
