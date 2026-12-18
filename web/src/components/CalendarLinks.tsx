// "Add to Google / Outlook" for one event: opens the event form in the user's own signed-in calendar (no OAuth).
import { googleCalendarUrl, outlookCalendarUrl, type CalEvent } from '../lib/export'

export function CalendarLinks({ event }: { event: CalEvent }) {
  return (
    <span className="cal-links">
      Add to <a href={googleCalendarUrl(event)} target="_blank" rel="noreferrer">Google</a>
      {' · '}<a href={outlookCalendarUrl(event)} target="_blank" rel="noreferrer">Outlook</a>
    </span>
  )
}
