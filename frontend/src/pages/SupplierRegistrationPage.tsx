import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Layout } from '../components/layout/Layout';
import { CaseSummaryAside } from '../components/supplier/CaseSummaryAside';
import { CorrectValueFieldset } from '../components/supplier/CorrectValueFieldset';
import { DocumentsCard } from '../components/supplier/DocumentsCard';
import { IdentifiersCard, type IdentifierFormValues } from '../components/supplier/IdentifiersCard';
import { ProposedValuesTable } from '../components/supplier/ProposedValuesTable';
import { RegistrationProgress } from '../components/supplier/RegistrationProgress';
import { ValidationResultCard } from '../components/supplier/ValidationResultCard';
import {
  errorMessage,
  identifiersOf,
  labelFor,
  newKey,
  resubmitRegistration,
  submitRegistration,
  supplierNameOf,
  useCaseBundle,
  type CaseBundle,
} from '../components/supplier/supplier-api';
import { Badge, GateBadge } from '../components/ui/Badge';
import { Banner } from '../components/ui/Banner';
import { apiClient } from '../lib/api-client';
import { IDENTIFIER_FIELDS, type InformationItem, type ValueRow } from '../types/supplier';

// A required identifier still awaiting the supplier's confirmation is listed like any other value.
const REQUIRED_IDENTIFIERS = ['legal_entity_name', 'tax_identifier', 'country_code'];

type Msg = { kind: 'error' | 'success'; text: string } | null;

function buildRows(b: CaseBundle): ValueRow[] {
  return b.items
    .filter((i) => !IDENTIFIER_FIELDS.includes(i.field_key) || (REQUIRED_IDENTIFIERS.includes(i.field_key) && !i.satisfies_required_field))
    .map((item) => ({ item, label: labelFor(b.fields, item.field_key), confirmed: item.satisfies_required_field }));
}

function ownerText(b: CaseBundle, unconfirmed: number): string {
  if (unconfirmed > 0) return 'You (confirm values)';
  const role = b.kase.next_action_owner_role;
  if (role === 'supplier_user') return 'You';
  return role ? 'Our review team' : 'None';
}

export function SupplierRegistrationPage() {
  const { caseId } = useParams<{ caseId: string }>();
  const { state, reload } = useCaseBundle(caseId);
  const [ids, setIds] = useState<IdentifierFormValues | null>(null);
  const [idMsg, setIdMsg] = useState<Msg>(null);
  const [idErrors, setIdErrors] = useState<Partial<Record<keyof IdentifierFormValues, string>>>({});
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [rowMsg, setRowMsg] = useState<Msg>(null);
  const [submitMsg, setSubmitMsg] = useState<Msg>(null);
  const [submitting, setSubmitting] = useState(false);
  const [correctBusy, setCorrectBusy] = useState(false);

  const bundle = state.kind === 'ready' ? state.data : null;
  const latest = bundle?.submissions[bundle.submissions.length - 1];

  useEffect(() => {
    if (bundle && ids === null) {
      setIds({ ...identifiersOf(latest), rep_email: '' });
    }
  }, [bundle, ids, latest]);

  const rows = useMemo(() => (bundle ? buildRows(bundle) : []), [bundle]);

  if (state.kind === 'loading') {
    return (
      <Layout>
        <p role="status">Loading your registration…</p>
      </Layout>
    );
  }
  if (state.kind === 'error' || !bundle || !ids || !caseId) {
    const notFound = state.kind === 'error' && state.status === 404;
    return (
      <Layout>
        <h1>{notFound ? 'Case not found' : 'Registration'}</h1>
        {state.kind === 'error' && (
          <p role="alert" className="mb-4">
            {notFound ? 'We could not find that case. Check the link or return to your cases.' : state.message}
          </p>
        )}
        <Link className="btn sec" to="/">
          Back to your cases
        </Link>
      </Layout>
    );
  }

  const gate = bundle.kase.registration_gate_status;
  const reference = bundle.kase.case_reference;
  const total = rows.length;
  const confirmedCount = rows.filter((r) => r.confirmed).length;
  const unconfirmed = total - confirmedCount;
  const allConfirmed = total > 0 && unconfirmed === 0;
  const fixable = gate === 'Resubmission Required' || gate === 'Validation Held';
  const canEditIds = gate === 'Draft' || fixable;
  const checkedAt = bundle.status?.updated_at ?? bundle.kase.updated_at;

  async function saveIdentifiers() {
    const errors: Partial<Record<keyof IdentifierFormValues, string>> = {};
    if (!ids?.legal_entity_name.trim()) errors.legal_entity_name = 'Enter the legal entity name.';
    if (!ids?.tax_identifier.trim()) errors.tax_identifier = 'Enter the tax identifier.';
    setIdErrors(errors);
    if (!ids || Object.keys(errors).length > 0 || !caseId) return;
    setSaving(true);
    setIdMsg(null);
    const body = {
      legal_entity_name: ids.legal_entity_name.trim(),
      tax_identifier: ids.tax_identifier.trim(),
      country_code: ids.country_code,
    };
    try {
      if (gate === 'Draft') await submitRegistration(caseId, body, newKey('submit'));
      else await resubmitRegistration(caseId, body, 'correction', 'identifier_correction', newKey('resubmit'));
      setIdMsg({ kind: 'success', text: 'Identifiers saved and sent for validation.' });
      await reload();
    } catch (e: unknown) {
      setIdMsg({ kind: 'error', text: errorMessage(e, 'The identifiers could not be saved.') });
    } finally {
      setSaving(false);
    }
  }

  async function confirm(row: ValueRow) {
    if (!caseId) return;
    setBusyId(row.item.information_id);
    setRowMsg(null);
    try {
      await apiClient.post<InformationItem>(`/cases/${caseId}/information-items/${row.item.information_id}/confirm`, {}, { idempotencyKey: newKey('confirm') });
      await reload();
    } catch (e: unknown) {
      setRowMsg({ kind: 'error', text: errorMessage(e, `${row.label} could not be confirmed.`) });
    } finally {
      setBusyId(null);
    }
  }

  async function correct(row: ValueRow, value: string) {
    if (!caseId) return;
    setCorrectBusy(true);
    setRowMsg(null);
    try {
      await apiClient.post<InformationItem>(
        `/cases/${caseId}/information-items/${row.item.information_id}/correct`,
        { value_text: value, state_reason: 'Corrected by supplier' },
        { idempotencyKey: newKey('correct') },
      );
      setRowMsg({ kind: 'success', text: `${row.label} corrected. Your earlier value is kept in the history.` });
      await reload();
    } catch (e: unknown) {
      setRowMsg({ kind: 'error', text: errorMessage(e, `${row.label} could not be corrected.`) });
    } finally {
      setCorrectBusy(false);
    }
  }

  async function submit() {
    if (!allConfirmed || !caseId) return;
    setSubmitting(true);
    setSubmitMsg(null);
    try {
      if (fixable) {
        await resubmitRegistration(caseId, identifiersOf(latest), 'resubmission', 'values_confirmed', newKey('resubmit'));
        setSubmitMsg({ kind: 'success', text: 'Your confirmed information was resubmitted.' });
      } else {
        setSubmitMsg({ kind: 'success', text: 'Your confirmed information has been recorded.' });
      }
      await reload();
    } catch (e: unknown) {
      setSubmitMsg({ kind: 'error', text: errorMessage(e, 'Your information could not be submitted.') });
    } finally {
      setSubmitting(false);
    }
  }

  const submitDisabled = !allConfirmed || submitting;

  return (
    <Layout>
      <h1>{`Register ${supplierNameOf(bundle)}`}</h1>
      <p className="mb-4 text-muted">
        Case reference <strong>{reference}</strong> · Registration gate: <GateBadge status={gate} /> · Registration is not qualification, approval, access or work authorization.
      </p>

      <RegistrationProgress gate={gate} />

      <Banner>
        {unconfirmed > 0 ? (
          <>
            <strong>Next action for you:</strong> review the {unconfirmed} values proposed from your uploaded documents and confirm or correct each one. Unconfirmed proposals do not count as submitted information.
          </>
        ) : gate === 'Draft' ? (
          <>
            <strong>Next action for you:</strong> save your entity identifiers to start registration.
          </>
        ) : (
          <>
            <strong>Next action for you:</strong> {allConfirmed ? 'submit your confirmed information, or wait for our team to contact you.' : 'upload your documents so values can be proposed for you to confirm.'}
          </>
        )}
      </Banner>

      <div className="grid gap-4 min-[761px]:grid-cols-[2fr_1fr]">
        <div>
          <IdentifiersCard
            values={ids}
            errors={idErrors}
            onChange={setIds}
            onSave={() => void saveIdentifiers()}
            saving={saving}
            readOnly={!canEditIds}
            message={idMsg}
          />

          <ValidationResultCard gate={gate} caseReference={reference} checkedAt={checkedAt} />

          <section className="card" aria-labelledby="pf">
            <h2 id="pf">3. Review and confirm proposed values</h2>
            <Banner kind="agent" role="status">
              <Badge tone="agent">Proposed by Pre-fill Agent</Badge> These values were read from your documents. They are suggestions until you confirm them.
            </Banner>
            {total === 0 ? (
              <p>No values have been proposed yet. Upload a document below and proposed values will appear here.</p>
            ) : (
              <ProposedValuesTable rows={rows} busyId={busyId} onConfirm={(r) => void confirm(r)} />
            )}
            {rowMsg && (
              <p role={rowMsg.kind === 'error' ? 'alert' : 'status'} className={`mt-2 font-semibold ${rowMsg.kind === 'error' ? 'text-err' : 'text-ok'}`}>
                {rowMsg.text}
              </p>
            )}
            {total > 0 && <CorrectValueFieldset rows={rows} busy={correctBusy} onCorrect={correct} />}
            <p className="mt-3">
              <strong aria-live="polite">{`${confirmedCount} of ${total} values confirmed.`}</strong> <span id="sub-h">{`All ${total} are required before you can submit.`}</span>
            </p>
            {submitMsg && (
              <p role={submitMsg.kind === 'error' ? 'alert' : 'status'} className={`font-semibold ${submitMsg.kind === 'error' ? 'text-err' : 'text-ok'}`}>
                {submitMsg.text}
              </p>
            )}
            <div className="mt-3 flex flex-wrap gap-2">
              <button
                className="btn"
                type="button"
                disabled={submitDisabled}
                aria-disabled={submitDisabled}
                aria-describedby="sub-h"
                onClick={() => void submit()}
              >
                Submit confirmed information
              </button>
              <Link className="btn sec" to="/">
                Save and continue later
              </Link>
            </div>
          </section>

          <DocumentsCard caseId={caseId} evidence={bundle.evidence} onUploaded={reload} />
        </div>

        <CaseSummaryAside
          caseId={caseId}
          caseReference={reference}
          stage={bundle.status?.stage ?? bundle.kase.current_stage}
          gate={gate}
          ownerText={ownerText(bundle, unconfirmed)}
          holdText={bundle.kase.case_status === 'Held' ? (bundle.status?.resubmission_explanation ?? 'Your case is on hold. Our team will contact you.') : 'None'}
        />
      </div>
    </Layout>
  );
}
