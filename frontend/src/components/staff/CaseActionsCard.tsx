import { useState } from 'react';
import { ApiError, apiClient } from '../../lib/api-client';
import { errorMessage, newKey } from '../supplier/supplier-api';

const KYC_ROLES = ['procurement_coordinator', 'compliance_risk_reviewer', 'system_owner'];
const VALIDATE_ROLES = ['procurement_coordinator', 'system_owner'];

export function canUseCaseActions(role: string): boolean {
  return KYC_ROLES.includes(role) || VALIDATE_ROLES.includes(role);
}

/** Design-missing card: extends the wireframe's card, button and hint components. Shown only to roles the API allows. */
export function CaseActionsCard({ caseId, role, onChanged }: { caseId: string; role: string; onChanged: () => Promise<void> | void }) {
  const [kycBusy, setKycBusy] = useState(false);
  const [kycMsg, setKycMsg] = useState<string | null>(null);
  const [kycErr, setKycErr] = useState<string | null>(null);
  const [reference, setReference] = useState('');
  const [source, setSource] = useState('human');
  const [note, setNote] = useState('');
  const [valBusy, setValBusy] = useState(false);
  const [valMsg, setValMsg] = useState<string | null>(null);
  const [valErr, setValErr] = useState<string | null>(null);
  const [unmet, setUnmet] = useState<string[]>([]);

  const mayKyc = KYC_ROLES.includes(role);
  const mayValidate = VALIDATE_ROLES.includes(role);
  if (!mayKyc && !mayValidate) return null;

  async function requestKyc() {
    setKycBusy(true);
    setKycMsg(null);
    setKycErr(null);
    try {
      await apiClient.post(`/cases/${caseId}/kyc-checks`, undefined, { idempotencyKey: newKey('kyc') });
      setKycMsg('KYC check requested. The result is assistance only and never sets Validated.');
      await onChanged();
    } catch (e: unknown) {
      setKycErr(errorMessage(e, 'The KYC check could not be requested.'));
    } finally {
      setKycBusy(false);
    }
  }

  async function recordValidated(e: React.FormEvent) {
    e.preventDefault();
    setValMsg(null);
    setValErr(null);
    setUnmet([]);
    if (!reference.trim()) {
      setValErr('Enter the authoritative reference for the validation outcome.');
      return;
    }
    setValBusy(true);
    try {
      await apiClient.post(`/cases/${caseId}/registration/validated`, {
        authoritative_reference: reference.trim(),
        outcome_source: source,
        note: note.trim() || undefined,
      });
      setValMsg('Registration recorded as Validated.');
      await onChanged();
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 400) {
        setValErr('Validated cannot be recorded yet. These conditions are not met:');
        setUnmet(err.detail.split(/[;,]\s*/).filter(Boolean));
      } else {
        setValErr(errorMessage(err, 'Validated could not be recorded.'));
      }
    } finally {
      setValBusy(false);
    }
  }

  return (
    <section className="card" aria-labelledby="actions">
      <h2 id="actions">Case actions</h2>
      {mayKyc && (
        <div>
          <div className="row">
            <button type="button" className="btn sec" disabled={kycBusy} onClick={() => void requestKyc()}>
              Request KYC check
            </button>
          </div>
          {kycMsg && <p role="status" className="mt-2 font-semibold text-ok">{kycMsg}</p>}
          {kycErr && <p role="alert" className="mt-2 font-semibold text-err">{kycErr}</p>}
        </div>
      )}
      {mayValidate && (
        <form onSubmit={(e) => void recordValidated(e)} noValidate>
          <fieldset>
            <legend>Record registration Validated</legend>
            <label htmlFor="val-ref">Authoritative reference</label>
            <input id="val-ref" type="text" value={reference} onChange={(e) => setReference(e.target.value)} />
            <label htmlFor="val-src">Outcome source</label>
            <select id="val-src" value={source} onChange={(e) => setSource(e.target.value)}>
              <option value="human">Accountable person</option>
              <option value="retained_system">Retained system</option>
            </select>
            <label htmlFor="val-note">Note (optional)</label>
            <textarea id="val-note" rows={2} value={note} onChange={(e) => setNote(e.target.value)} />
            <div className="row">
              <button type="submit" className="btn" disabled={valBusy}>
                Record Validated
              </button>
            </div>
            {valMsg && <p role="status" className="mt-2 font-semibold text-ok">{valMsg}</p>}
            {valErr && <p role="alert" className="mt-2 font-semibold text-err">{valErr}</p>}
            {unmet.length > 0 && (
              <ul aria-label="Unmet guards">
                {unmet.map((u) => (
                  <li key={u}>{u}</li>
                ))}
              </ul>
            )}
          </fieldset>
        </form>
      )}
    </section>
  );
}
