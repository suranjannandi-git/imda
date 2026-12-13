import { Link } from 'react-router-dom';
import { Badge, GateBadge } from '../ui/Badge';

interface Props {
  caseId: string;
  caseReference: string;
  stage: string;
  gate: string | undefined;
  ownerText: string;
  holdText: string;
}

/** Wireframe 1 aside: Case summary and "Need help?". */
export function CaseSummaryAside({ caseId, caseReference, stage, gate, ownerText, holdText }: Props) {
  return (
    <aside aria-label="Case summary and help">
      <section className="card" aria-labelledby="sum">
        <h2 id="sum">Case summary</h2>
        <dl className="grid grid-cols-1 gap-x-3 gap-y-1 min-[761px]:grid-cols-[max-content_1fr]">
          <dt className="font-semibold">Stage</dt>
          <dd className="m-0">{stage}</dd>
          <dt className="font-semibold">Status</dt>
          <dd className="m-0">
            <GateBadge status={gate} />
          </dd>
          <dt className="font-semibold">Owner of next action</dt>
          <dd className="m-0">{ownerText}</dd>
          <dt className="font-semibold">Hold reason</dt>
          <dd className="m-0">{holdText}</dd>
          <dt className="font-semibold">Later stages</dt>
          <dd className="m-0">
            <Badge tone="def">Deferred, not implemented</Badge>
          </dd>
        </dl>
      </section>
      <section className="card" aria-labelledby="help">
        <h2 id="help">Need help?</h2>
        <p>
          If you cannot complete this page, use the support route. Your case reference <strong>{caseReference}</strong> is kept so no one asks you to start again.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Link className="btn sec" to={`/supplier/cases/${caseId}/status#support`}>
            Request manual support
          </Link>
        </div>
      </section>
    </aside>
  );
}
