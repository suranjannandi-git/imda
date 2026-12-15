import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { DispositionForm } from '../components/staff/DispositionForm';
import { jsonResponse } from '../test/render';
import type { ReviewTask } from '../types/staff';

const TASK: ReviewTask = {
  task_id: 't1',
  case_id: 'c1',
  gate_id: 'g1',
  review_type: 'compliance_risk_kyc_pending',
  task_status: 'Open',
  accountable_route: 'compliance_risk',
  required_action_text: 'Review Pending KYC result',
  supplier_visible: false,
  created_at: '2026-12-13T09:41:00Z',
  updated_at: '2026-12-13T09:41:00Z',
};

describe('DispositionForm', () => {
  it('is disabled with the owner-only hint for a non-owner role', () => {
    render(<DispositionForm task={TASK} canRecord={false} roleName="Procurement coordinator" onRecorded={() => undefined} />);
    const button = screen.getByRole('button', { name: 'Record disposition' });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByText(/Only the accountable human records this\. You are signed in as Procurement coordinator/)).toBeInTheDocument();
  });

  it('records a disposition with an idempotency key and shows success', async () => {
    const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>().mockResolvedValue(jsonResponse({ ...TASK, task_status: 'Dispositioned' }));
    vi.stubGlobal('fetch', fetchMock);
    const onRecorded = vi.fn();
    render(<DispositionForm task={TASK} canRecord roleName="Compliance/Risk reviewer" onRecorded={onRecorded} />);
    const user = userEvent.setup();
    const button = screen.getByRole('button', { name: 'Record disposition' });
    expect(button).toBeEnabled();
    await user.selectOptions(screen.getByLabelText(/Disposition for/), 'Evidence accepted by Compliance/Risk');
    await user.type(screen.getByLabelText(/Reason/), 'Identity verified');
    await user.click(button);
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Disposition recorded: Evidence accepted by Compliance/Risk'));
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toContain('/review-tasks/t1/disposition');
    const headers = init?.headers as Record<string, string>;
    expect(headers['Idempotency-Key']).toBeTruthy();
    expect(JSON.parse(String(init?.body))).toEqual({ disposition_code: 'resolved', disposition_note: 'Identity verified' });
    expect(onRecorded).toHaveBeenCalled();
  });

  it('shows the API error and requires a choice first', async () => {
    const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>().mockResolvedValue(jsonResponse({ detail: 'Task already dispositioned' }, 400));
    vi.stubGlobal('fetch', fetchMock);
    render(<DispositionForm task={TASK} canRecord roleName="Compliance/Risk reviewer" onRecorded={() => undefined} />);
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: 'Record disposition' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Choose a disposition.');
    expect(fetchMock).not.toHaveBeenCalled();
    await user.selectOptions(screen.getByLabelText(/Disposition for/), 'Escalate to specialist review');
    await user.type(screen.getByLabelText(/Reason/), 'Needs specialist');
    await user.click(screen.getByRole('button', { name: 'Record disposition' }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Task already dispositioned'));
  });

  it('is disabled when there is no open task', () => {
    render(<DispositionForm task={{ ...TASK, task_status: 'Dispositioned' }} canRecord roleName="Compliance/Risk reviewer" onRecorded={() => undefined} />);
    expect(screen.getByRole('button', { name: 'Record disposition' })).toBeDisabled();
  });
});
