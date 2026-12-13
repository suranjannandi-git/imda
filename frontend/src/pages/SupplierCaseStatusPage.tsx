import { useEffect, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { Layout } from '../components/layout/Layout';
import { CaseStatusCard } from '../components/supplier/CaseStatusCard';
import { CorrectResubmitForm } from '../components/supplier/CorrectResubmitForm';
import { buildHistory, HistoryTable } from '../components/supplier/HistoryTable';
import { ManualSupportCard, type SupportOutcome } from '../components/supplier/ManualSupportCard';
import { MessagesCard } from '../components/supplier/MessagesCard';
import { errorMessage, newKey, supplierNameOf, useCaseBundle } from '../components/supplier/supplier-api';
import { Banner } from '../components/ui/Banner';
import { apiClient } from '../lib/api-client';
import type { SupplierTask } from '../types/supplier';

export function SupplierCaseStatusPage() {
  const { caseId } = useParams<{ caseId: string }>();
  const { hash } = useLocation();
  const { state, reload } = useCaseBundle(caseId);
  const [support, setSupport] = useState<SupportOutcome>({ kind: 'idle' });
  const ready = state.kind === 'ready';

  useEffect(() => {
    if (ready && hash === '#support') {
      const el = document.getElementById('support');
      el?.scrollIntoView?.();
      el?.focus();
    }
  }, [ready, hash]);

  if (state.kind === 'loading') {
    return (
      <Layout>
        <p role="status">Loading your case status…</p>
      </Layout>
    );
  }
  if (state.kind === 'error' || !caseId) {
    const notFound = state.kind === 'error' && state.status === 404;
    return (
      <Layout>
        <h1>{notFound ? 'Case not found' : 'Your case status'}</h1>
        <p role="alert" className="mb-4">
          {state.kind === 'error' && !notFound ? state.message : 'We could not find that case. Check the link or return to your cases.'}
        </p>
        <Link className="btn sec" to="/">
          Back to your cases
        </Link>
      </Layout>
    );
  }

  const b = state.data;
  const gate = b.kase.registration_gate_status;
  const status = b.status;
  const reference = b.kase.case_reference;
  const needsAction = gate === 'Resubmission Required' || gate === 'Validation Held';
  const held = b.kase.case_status === 'Held' || gate === 'Validation Held';
  const latest = b.submissions[b.submissions.length - 1];
  const ownerRole = b.kase.next_action_owner_role;
  const responsible = needsAction
    ? 'You (the correction) and our review team. Procurement Operations is your contact.'
    : ownerRole === 'supplier_user'
      ? 'You'
      : 'Our review team. Procurement Operations is your contact.';

  async function requestSupport(how: string, contact: string) {
    if (!caseId) return;
    setSupport({ kind: 'saving' });
    let code = 201;
    try {
      await apiClient.post<SupplierTask>(
        `/cases/${caseId}/manual-support-requests`,
        { reason_text: 'Supplier asked for manual support', preferred_contact: contact ? `${how}: ${contact}` : how },
        { idempotencyKey: newKey('support'), onStatus: (s) => (code = s) },
      );
      setSupport({ kind: code === 200 ? 'existing' : 'created', reference });
    } catch (e: unknown) {
      setSupport({ kind: 'error', text: errorMessage(e, 'Your support request could not be sent.') });
    }
  }

  return (
    <Layout>
      <h1>Your case status</h1>
      <p className="mb-4 text-muted">
        Case reference <strong>{reference}</strong> · {supplierNameOf(b)}
      </p>

      {status?.requested_action_text ? (
        <Banner kind="warn">
          <strong>Action needed from you:</strong> {status.requested_action_text}
        </Banner>
      ) : (
        <Banner>{status?.registration_status_text ?? 'Your case status is not available right now.'}</Banner>
      )}

      <div className="grid gap-4 min-[761px]:grid-cols-[2fr_1fr]">
        <div>
          <CaseStatusCard
            stage={status?.stage ?? b.kase.current_stage}
            gate={gate}
            whatNext={status?.requested_action_text ?? status?.registration_status_text ?? 'We will contact you if anything is needed from you.'}
            responsible={responsible}
            whyHold={held ? (status?.resubmission_explanation ?? 'Your case is on hold while a check is completed.') : 'Your case is not on hold.'}
            updatedAt={status?.updated_at ?? b.kase.updated_at}
          />
          <CorrectResubmitForm caseId={caseId} enabled={needsAction} latest={latest} onDone={reload} />
          <HistoryTable entries={buildHistory(b)} />
        </div>
        <aside aria-label="Notices and support">
          <MessagesCard notifications={b.notifications} />
          <ManualSupportCard caseReference={reference} outcome={support} onRequest={(how, c) => void requestSupport(how, c)} />
          <p className="mb-4 border-2 border-dashed border-[#6b7385] bg-white px-3 py-2 text-[0.85rem] text-muted">
            {status?.deferred_stages_text ?? 'Later stages are Deferred, not implemented.'}
          </p>
        </aside>
      </div>
    </Layout>
  );
}
