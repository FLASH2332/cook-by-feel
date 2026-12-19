// The bell in the header, popups for new notifications, and the upload bar. Mounted once in the nav.
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { createPortal } from 'react-dom'
import { Link, useNavigate } from 'react-router-dom'
import { onOAuthReturn } from '../services/account'
import { finishConnect } from '../services/calendar'
import { uploads } from '../lib/uploads'
import { fresh, listNotes, markRead, safeLink, type Note } from '../services/notifications'
import './Notifier.css'

const SEEN = 'andaaz-notes-seen', SLOW = 30_000, FAST = 5_000

export function Notifier() {
  const nav = useNavigate()
  const [unread, setUnread] = useState(0)
  const [toasts, setToasts] = useState<Note[]>([])
  const up = useSyncExternalStore(uploads.subscribe, uploads.get)
  const busy = useRef(false)
  busy.current = up.phase === 'uploading' || up.phase === 'reading'

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>, stop = false
    const tick = async () => {
      if (!document.hidden) {
        try {
          const r = await listNotes()
          if (stop) return
          setUnread(r.unread)
          const seen = localStorage.getItem(SEEN)
          const news = fresh(r.notifications, seen)
          if (r.notifications.length) localStorage.setItem(SEEN, r.notifications.reduce((m, n) => (n.id > m ? n.id : m), seen ?? ''))
          for (const n of news) { const m = n.link.match(/^\/recipe\/([^/]+)/); if (m) uploads.finished(m[1]) }
          if (news.length) {
            setToasts((t) => [...t, ...news.slice(-3)])
            if ('Notification' in window && Notification.permission === 'granted') news.slice(-3).forEach((n) => new Notification(n.title, { body: n.body }))
          }
        } catch { /* offline or signed out: try again next time */ }
      }
      if (!stop) timer = setTimeout(tick, busy.current ? FAST : SLOW)
    }
    const wake = () => { if (!document.hidden) { clearTimeout(timer); void tick() } }
    document.addEventListener('visibilitychange', wake)
    void tick()
    return () => { stop = true; clearTimeout(timer); document.removeEventListener('visibilitychange', wake) }
  }, [])

  useEffect(() => onOAuthReturn('nylas', (p) => { nav('/calendar'); void finishConnect(p) }), [nav])   // Nylas returns to the home address

  useEffect(() => {
    if (!toasts.length) return
    const t = setTimeout(() => setToasts((x) => x.slice(1)), 8000)
    return () => clearTimeout(t)
  }, [toasts])

  const open = (n: Note) => {
    setToasts((t) => t.filter((x) => x.id !== n.id))
    void markRead({ ids: [n.id] }).then((r) => setUnread(r.unread)).catch(() => {})
    if (safeLink(n.link)) nav(n.link)
  }

  return (
    <>
      <Link to="/notifications" className="bell" aria-label={unread ? `Notifications, ${unread} new` : 'Notifications'}>
        <span aria-hidden>🔔</span>{unread > 0 && <b className="bell-n">{unread > 9 ? '9+' : unread}</b>}
      </Link>
      {createPortal(<>
      <div className="toasts" role="status" aria-live="polite">
        {toasts.map((n) => (
          <button key={n.id} className="toast" onClick={() => open(n)}><strong>{n.title}</strong><span>{n.body}</span></button>
        ))}
      </div>
      {up.phase !== 'idle' && (
        <div className="upbar" role="status" aria-live="polite">
          {up.phase === 'uploading' && (<>
            <span>Uploading {up.pct}%. Keep this tab open until it finishes.</span>
            <div className="bar" role="progressbar" aria-valuenow={up.pct} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${up.pct}%` }} /></div>
          </>)}
          {up.phase === 'reading' && (<>
            <span>We're reading your video, you can keep using the app. We'll tell you when it's ready. <Link to={`/upload?id=${up.id}`}>See progress</Link></span>
            <button className="link-btn" onClick={() => uploads.dismiss()}>Dismiss</button>
          </>)}
          {up.phase === 'failed' && (<>
            <span className="error" role="alert">The upload did not finish: {up.error}</span>
            <button className="btn btn-quiet" onClick={() => uploads.retry()}>Try again</button>
            <button className="link-btn" onClick={() => uploads.dismiss()}>Dismiss</button>
          </>)}
        </div>
      )}
      </>, document.body)}
    </>
  )
}
