import type { ItsmLink, StaffNotification } from '../../types/staff';
import { Badge, type BadgeTone } from '../ui/Badge';

const CHANNEL_LABELS: Record<string, string> = { portal_inbox: 'Portal inbox', email: 'Email', sms: 'SMS', messaging: 'Messaging' };

function ticketBadge(state: string): { tone: BadgeTone; text: string } {
  if (state === 'Open') return { tone: 'info', text: 'Ticket open' };
  if (state === 'In Progress') return { tone: 'info', text: 'Ticket in progress' };
  if (state === 'Closed') return { tone: 'def', text: 'Ticket closed' };
  return { tone: 'def', text: 'Ticket state unknown' };
}

function noticeBadge(n: StaffNotification): { tone: BadgeTone; text: string } {
  switch (n.delivery_status) {
    case 'Delivered':
      return { tone: 'ok', text: 'Delivered' };
    case 'Failed':
      return { tone: 'err', text: 'Delivery failed' };
    case 'Suppressed':
      return { tone: 'def', text: 'Not sent (no channel consent)' };
    default:
      return { tone: 'info', text: n.delivery_status };
  }
}

export function ItsmNoticesCard({ itsm, notifications }: { itsm: ItsmLink[] | null; notifications: StaffNotification[] | null }) {
  return (
    <section className="card" aria-labelledby="itsm">
      <h2 id="itsm">ITSM and notices</h2>
      {itsm === null ? (
        <p className="hint">ITSM ticket status is not available for your role.</p>
      ) : itsm.length === 0 ? (
        <p>No ITSM ticket is linked yet.</p>
      ) : (
        itsm.map((l) => {
          const b = ticketBadge(l.ticket_state);
          return (
            <p key={l.itsm_link_id}>
              ITSM ticket <strong>{l.ticket_reference}</strong>: <Badge tone={b.tone}>{b.text}</Badge>
            </p>
          );
        })
      )}
      <p className="hint">Ticket status is service-management state only. A closed ticket is never shown as supplier approval.</p>
      <h3>Notices</h3>
      {notifications === null ? (
        <p className="hint">Notices are not available for your role.</p>
      ) : notifications.length === 0 ? (
        <p className="hint">No notices have been sent for this case.</p>
      ) : (
        <ul>
          {notifications.map((n) => {
            const b = noticeBadge(n);
            return (
              <li key={n.delivery_id}>
                {CHANNEL_LABELS[n.channel] ?? n.channel} <Badge tone={b.tone}>{b.text}</Badge>
                {n.delivery_status === 'Failed' && n.followup_task_id ? ' – follow-up task open' : ''}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
