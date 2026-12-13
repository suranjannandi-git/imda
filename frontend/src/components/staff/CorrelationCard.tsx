import type { CaseCorrelation } from '../../types/staff';

export function CorrelationCard({ caseReference, correlation }: { caseReference: string; correlation: CaseCorrelation | null }) {
  return (
    <section className="card" aria-labelledby="cor">
      <h2 id="cor">Correlation</h2>
      <dl className="kv">
        <dt>Case ID</dt>
        <dd>{caseReference}</dd>
        {correlation === null ? (
          <>
            <dt>Other references</dt>
            <dd>Not available for your role.</dd>
          </>
        ) : (
          <>
            <dt>Supplier Lifecycle record</dt>
            <dd>{correlation.supplier_lifecycle_reference ?? 'Not yet assigned'}</dd>
            <dt>Master-data record</dt>
            <dd>{correlation.master_data_reference ?? 'Not yet assigned'}</dd>
            <dt>ITSM ticket</dt>
            <dd>{correlation.itsm_ticket_reference ?? 'Not yet assigned'}</dd>
            <dt>Vendor-code reference</dt>
            <dd>{correlation.vendor_code_reference ?? 'None (deferred)'}</dd>
          </>
        )}
      </dl>
      {correlation?.correlation_status === 'Mismatch' && (
        <p role="alert" className="mt-2 font-semibold text-err">
          The correlated references do not match. An exception is open for the system owner.
        </p>
      )}
    </section>
  );
}
