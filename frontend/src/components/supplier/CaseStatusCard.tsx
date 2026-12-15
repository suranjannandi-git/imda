import { Badge, gateTone } from '../ui/Badge';
import { formatUtc } from '../../lib/utils';

interface Props {
  stage: string;
  gate: string | undefined;
  whatNext: string;
  responsible: string;
  whyHold: string;
  updatedAt: string | null | undefined;
}

function gateText(gate: string | undefined): string {
  if (gate === 'Validation Held') return 'On hold (Validation Held)';
  if (gate === 'Resubmission Required') return 'Correction needed (Resubmission Required)';
  return gate ?? 'Not available';
}

/** Wireframe 2 "Where your case stands". Every sentence is template text from GET /supplier-status. */
export function CaseStatusCard({ stage, gate, whatNext, responsible, whyHold, updatedAt }: Props) {
  return (
    <section className="card" aria-labelledby="st">
      <h2 id="st">Where your case stands</h2>
      <dl className="grid grid-cols-1 gap-x-3 gap-y-1 min-[761px]:grid-cols-[max-content_1fr]">
        <dt className="font-semibold">Current stage</dt>
        <dd className="m-0">{stage}</dd>
        <dt className="font-semibold">Registration status</dt>
        <dd className="m-0">
          <Badge tone={gateTone(gate)}>{gateText(gate)}</Badge>
        </dd>
        <dt className="font-semibold">What happens next</dt>
        <dd className="m-0">{whatNext}</dd>
        <dt className="font-semibold">Who is responsible now</dt>
        <dd className="m-0">{responsible}</dd>
        <dt className="font-semibold">Why the case is on hold</dt>
        <dd className="m-0">{whyHold}</dd>
        <dt className="font-semibold">Last updated</dt>
        <dd className="m-0">{formatUtc(updatedAt)}</dd>
      </dl>
      <p className="hint">This status does not mean you are qualified, approved, given access, authorized to receive work, or issued a vendor code.</p>
    </section>
  );
}
