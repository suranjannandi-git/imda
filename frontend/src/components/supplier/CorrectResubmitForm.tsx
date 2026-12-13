import { useId, useRef, useState } from 'react';
import { errorMessage, identifiersOf, newKey, resubmitRegistration, uploadEvidence } from './supplier-api';
import type { RegistrationSubmission } from '../../types/supplier';

interface Props {
  caseId: string;
  /** The gate must allow a resubmission (Resubmission Required or Validation Held). */
  enabled: boolean;
  latest: RegistrationSubmission | undefined;
  onDone: () => Promise<void>;
}

const WHAT = [
  { value: 'cancelled_cheque', label: 'Cancelled cheque (clearer copy)' },
  { value: 'registered_address', label: 'Registered address' },
];

/** Wireframe 2 "Correct and resubmit": upload evidence metadata, then POST the resubmission. */
export function CorrectResubmitForm({ caseId, enabled, latest, onDone }: Props) {
  const uid = useId();
  const fileRef = useRef<HTMLInputElement>(null);
  const [what, setWhat] = useState(WHAT[0].value);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ kind: 'error' | 'success'; text: string } | null>(null);

  function reset() {
    setWhat(WHAT[0].value);
    setNote('');
    setMsg(null);
    if (fileRef.current) fileRef.current.value = '';
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!latest) {
      setMsg({ kind: 'error', text: 'There is no earlier submission to correct.' });
      return;
    }
    setBusy(true);
    setMsg(null);
    try {
      const file = fileRef.current?.files?.[0];
      if (file) await uploadEvidence(caseId, file);
      await resubmitRegistration(caseId, identifiersOf(latest), 'correction', what, newKey('resubmit'));
      setMsg({ kind: 'success', text: 'Your correction was resubmitted. It has gone to the team that asked for it.' });
      if (fileRef.current) fileRef.current.value = '';
      setNote('');
      await onDone();
    } catch (err: unknown) {
      setMsg({ kind: 'error', text: errorMessage(err, 'Your correction could not be resubmitted.') });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card" aria-labelledby="fix">
      <h2 id="fix">Correct and resubmit</h2>
      {!enabled && <p className="hint mb-2">Nothing is waiting for you to correct right now.</p>}
      <form noValidate onSubmit={(e) => void submit(e)}>
        <label htmlFor={`${uid}-what`}>What to correct</label>
        <select id={`${uid}-what`} value={what} disabled={!enabled || busy} onChange={(e) => setWhat(e.target.value)}>
          {WHAT.map((w) => (
            <option key={w.value} value={w.value}>
              {w.label}
            </option>
          ))}
        </select>
        <label htmlFor={`${uid}-up`}>Upload corrected document</label>
        <input
          id={`${uid}-up`}
          ref={fileRef}
          type="file"
          disabled={!enabled || busy}
          aria-describedby={`${uid}-up-h`}
          className="w-full rounded border border-[#6b7385] bg-white p-2"
        />
        <p className="hint" id={`${uid}-up-h`}>
          Your earlier upload and this one are both kept. Nothing is overwritten.
        </p>
        <label htmlFor={`${uid}-note`}>Message to Procurement Operations (optional)</label>
        <textarea id={`${uid}-note`} rows={3} value={note} disabled={!enabled || busy} onChange={(e) => setNote(e.target.value)} />
        <p className="hint">Messages are not sent with a resubmission. Use Manual support below to talk to the team.</p>
        {msg && (
          <p role={msg.kind === 'error' ? 'alert' : 'status'} className={`mt-3 font-semibold ${msg.kind === 'error' ? 'text-err' : 'text-ok'}`}>
            {msg.text}
          </p>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          <button className="btn" type="submit" disabled={!enabled || busy}>
            {busy ? 'Resubmitting…' : 'Resubmit'}
          </button>
          <button className="btn sec" type="button" disabled={busy} onClick={reset}>
            Cancel
          </button>
        </div>
      </form>
      <p className="hint">Resubmitting does not make you qualified or approved. It sends the new document to the team that asked for it.</p>
    </section>
  );
}
