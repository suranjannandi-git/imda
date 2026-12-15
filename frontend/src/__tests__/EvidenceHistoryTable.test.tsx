import { describe, expect, it, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { EvidenceHistoryTable } from '../components/staff/EvidenceHistoryTable';
import type { AuditEvent } from '../types/staff';

function event(id: number, over: Partial<AuditEvent> = {}): AuditEvent {
  return {
    audit_event_id: id,
    event_type: 'registration.submitted',
    actor_type: 'user',
    outcome_class: 'system_event',
    source_reference: 'Portal',
    prior_status: 'Draft',
    resulting_status: 'Submitted',
    reason_reference: 'Registration submitted',
    occurred_at: '2026-12-13T09:12:00Z',
    ...over,
  };
}

const EVENTS: AuditEvent[] = [
  event(3, { actor_type: 'user', outcome_class: 'accountable_human_outcome', reason_reference: 'Correction request sent', occurred_at: '2026-12-13T10:05:00Z', prior_status: null, resulting_status: 'Open' }),
  event(2, { actor_type: 'agent', agent_type: 'kyc', outcome_class: 'agent_assistance', reason_reference: 'Outcome Pending recorded', occurred_at: '2026-12-13T09:41:00Z', prior_status: null, resulting_status: 'Pending' }),
  event(1),
];

describe('EvidenceHistoryTable', () => {
  it('shows actor, type badge, source and prior to resulting state', () => {
    render(<EvidenceHistoryTable caseReference="VO-2026-004817" events={EVENTS} total={3} page={0} pageSize={25} onPage={() => undefined} />);
    expect(screen.getByRole('heading', { name: /Evidence history – VO-2026-004817/ })).toBeInTheDocument();
    const table = screen.getByRole('table');
    const rows = within(table).getAllByRole('row');
    expect(rows).toHaveLength(4);
    expect(within(rows[1]).getByText('Accountable human action')).toBeInTheDocument();
    expect(within(rows[2]).getByText('Agent assistance')).toBeInTheDocument();
    expect(within(rows[2]).getByText('KYC Agent')).toBeInTheDocument();
    expect(within(rows[3]).getByText('Supplier action')).toBeInTheDocument();
    expect(within(rows[3]).getByText('Draft to Submitted')).toBeInTheDocument();
    expect(within(rows[2]).getByText('– to Pending')).toBeInTheDocument();
    expect(screen.getByText(/Showing 3 of 3 entries/)).toBeInTheDocument();
  });

  it('disables both paging buttons on a single page', () => {
    render(<EvidenceHistoryTable caseReference="VO-1" events={EVENTS} total={3} page={0} pageSize={25} onPage={() => undefined} />);
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled();
  });

  it('pages: first page enables Next only, last page enables Previous only', async () => {
    const onPage = vi.fn();
    const user = userEvent.setup();
    const { rerender } = render(<EvidenceHistoryTable caseReference="VO-1" events={EVENTS.slice(0, 2)} total={5} page={0} pageSize={2} onPage={onPage} />);
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Next page' }));
    expect(onPage).toHaveBeenCalledWith(1);
    expect(screen.getByText(/Showing 2 of 5 entries/)).toBeInTheDocument();
    rerender(<EvidenceHistoryTable caseReference="VO-1" events={EVENTS.slice(0, 1)} total={5} page={2} pageSize={2} onPage={onPage} />);
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Previous page' }));
    expect(onPage).toHaveBeenCalledWith(1);
  });

  it('shows an empty state', () => {
    render(<EvidenceHistoryTable caseReference="VO-1" events={[]} total={0} page={0} pageSize={25} onPage={() => undefined} />);
    expect(screen.getByRole('status')).toHaveTextContent('No history entries');
  });
});
