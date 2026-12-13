import { useId, useState } from 'react';

export type SupportOutcome =
  | { kind: 'idle' }
  | { kind: 'saving' }
  | { kind: 'created' | 'existing'; reference: string }
  | { kind: 'error'; text: string };

interface Props {
  caseReference: string;
  outcome: SupportOutcome;
  onRequest: (how: string, contact: string) => void;
}

const HOW = ['Phone call', 'Email', 'Postal documents'];

/** Wireframe 2 "Manual support" card (the #support anchor target). */
export function ManualSupportCard({ caseReference, outcome, onRequest }: Props) {
  const uid = useId();
  const [how, setHow] = useState(HOW[0]);
  const [contact, setContact] = useState('');
  const [error, setError] = useState<string | null>(null);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (how === 'Phone call' && !contact.trim()) {
      setError('Enter a contact number so we can call you.');
      return;
    }
    setError(null);
    onRequest(how, contact.trim());
  }

  return (
    <section className="card" id="support" tabIndex={-1} aria-labelledby="sup">
      <h2 id="sup">Manual support</h2>
      <p>Cannot use the online steps? Ask for help and keep your case reference.</p>
      <form noValidate onSubmit={submit}>
        <label htmlFor={`${uid}-how`}>How should we reach you?</label>
        <select id={`${uid}-how`} value={how} onChange={(e) => setHow(e.target.value)}>
          {HOW.map((h) => (
            <option key={h}>{h}</option>
          ))}
        </select>
        <label htmlFor={`${uid}-ph`}>Contact number</label>
        <input
          id={`${uid}-ph`}
          type="text"
          value={contact}
          autoComplete="tel"
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${uid}-e` : undefined}
          onChange={(e) => setContact(e.target.value)}
        />
        {error && (
          <p id={`${uid}-e`} role="alert" className="hint font-semibold text-err">
            {error}
          </p>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          <button className="btn" type="submit" disabled={outcome.kind === 'saving'}>
            {outcome.kind === 'saving' ? 'Sending…' : 'Request manual support'}
          </button>
        </div>
      </form>
      {outcome.kind === 'created' && (
        <p role="status" className="mt-3 font-semibold text-ok">
          {`Your request was received. Reference ${outcome.reference} is attached to it.`}
        </p>
      )}
      {outcome.kind === 'existing' && (
        <p role="status" className="mt-3 font-semibold">
          {`You already have an open support request. Reference ${outcome.reference} is attached to it.`}
        </p>
      )}
      {outcome.kind === 'error' && (
        <p role="alert" className="mt-3 font-semibold text-err">
          {outcome.text}
        </p>
      )}
      <p className="hint">{`Reference ${caseReference} is attached to your request.`}</p>
    </section>
  );
}
