import { Badge, type BadgeTone } from '../ui/Badge';
import type { SupplierNotification } from '../../types/supplier';

const CHANNEL: Record<string, string> = { portal_inbox: 'Portal inbox', email: 'Email', sms: 'SMS' };

function status(s: string): { tone: BadgeTone; text: string } {
  if (s === 'Delivered') return { tone: 'ok', text: 'Delivered' };
  if (s === 'Queued' || s === 'Sent') return { tone: 'info', text: s };
  return { tone: 'warn', text: 'Not delivered' };
}

/** Wireframe 2 aside "Messages sent to you", from GET /notifications. */
export function MessagesCard({ notifications }: { notifications: SupplierNotification[] }) {
  return (
    <section className="card" aria-labelledby="notes">
      <h2 id="notes">Messages sent to you</h2>
      {notifications.length === 0 ? (
        <p>No messages have been sent yet.</p>
      ) : (
        <ul className="list-disc pl-6">
          {notifications.map((n) => {
            const st = status(n.delivery_status);
            const notDelivered = st.tone === 'warn';
            return (
              <li key={n.delivery_id}>
                {CHANNEL[n.channel] ?? n.channel}
                {n.channel === 'portal_inbox' && n.subject_text ? `: "${n.subject_text}"` : ''} <Badge tone={st.tone}>{st.text}</Badge>
                {notDelivered && n.channel !== 'portal_inbox' ? ' – use the link in your portal inbox.' : ''}
              </li>
            );
          })}
        </ul>
      )}
      <p className="hint">Each message links back to this page.</p>
    </section>
  );
}
