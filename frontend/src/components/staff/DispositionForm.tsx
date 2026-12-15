import { useState } from 'react';
import { apiClient } from '../../lib/api-client';
import type { DispositionCode, ReviewTask } from '../../types/staff';
import { errorMessage, newKey } from '../supplier/supplier-api';

const OPTIONS: ReadonlyArray<{ label: string; code: DispositionCode }> = [
  { label: 'Request supplier resubmission', code: 'resubmission_requested' },
  { label: 'Evidence accepted by Compliance/Risk', code: 'resolved' },
  { label: 'Escalate to specialist review', code: 'escalated' },
];

export function DispositionForm({
  task,
  canRecord,
  roleName,
  onRecorded,
}: {
  task: ReviewTask | null;
  canRecord: boolean;
  roleName: string;
  onRecorded: () => Promise<void> | void;
}) {
  const [code, setCode] = useState('');
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const open = task !== null && (task.task_status === 'Open' || task.task_status === 'In Progress');
  const enabled = canRecord && open && !busy;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!task || !enabled) return;
    setError(null);
    setDone(null);
    if (!code) {
      setError('Choose a disposition.');
      return;
    }
    if (!reason.trim()) {
      setError('Enter a reason. It is kept in the audit history.');
      return;
    }
    setBusy(true);
    try {
      await apiClient.post<ReviewTask>(
        `/review-tasks/${task.task_id}/disposition`,
        { disposition_code: code, disposition_note: reason.trim() },
        { idempotencyKey: newKey('disposition') },
      );
      const label = OPTIONS.find((o) => o.code === code)?.label ?? code;
      setDone(`Disposition recorded: ${label}. The task is now Dispositioned.`);
      setCode('');
      setReason('');
      await onRecorded();
    } catch (err: unknown) {
      setError(errorMessage(err, 'The disposition could not be recorded.'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={(e) => void submit(e)} noValidate>
      <fieldset>
        <legend>Record a disposition (Compliance/Risk reviewer only)</legend>
        <label htmlFor="disp">Disposition for &quot;{task ? task.required_action_text : 'no open task'}&quot;</label>
        <select id="disp" value={code} onChange={(e) => setCode(e.target.value)} disabled={!enabled}>
          <option value="">Choose a disposition</option>
          {OPTIONS.map((o) => (
            <option key={o.code} value={o.code}>
              {o.label}
            </option>
          ))}
        </select>
        <label htmlFor="why">Reason (kept in the audit history)</label>
        <textarea id="why" rows={2} value={reason} onChange={(e) => setReason(e.target.value)} disabled={!enabled} aria-describedby="why-h" />
        <p className="hint" id="why-h">
          A recorded disposition is the accountable outcome. The gate moves only on that outcome.
        </p>
        <div className="row">
          <button className="btn" type="submit" disabled={!enabled} aria-disabled={!enabled}>
            Record disposition
          </button>
        </div>
        {done && (
          <p role="status" className="mt-2 font-semibold text-ok">
            {done}
          </p>
        )}
        {error && (
          <p role="alert" className="mt-2 font-semibold text-err">
            {error}
          </p>
        )}
      </fieldset>
      {!canRecord && (
        <p className="hint">
          Only the accountable human records this. You are signed in as {roleName}, so the button is unavailable to you; the form is shown for review.
        </p>
      )}
      {canRecord && !open && <p className="hint">There is no open task for you to record a disposition on.</p>}
    </form>
  );
}
