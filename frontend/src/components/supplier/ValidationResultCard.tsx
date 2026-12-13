import { Badge } from '../ui/Badge';
import { DataTable } from '../ui/DataTable';
import { formatUtc } from '../../lib/utils';

const HOLD_TEXT =
  'We could not complete validation of your tax identifier. Your case is on hold. Our team has been assigned and will contact you. You may also use the support route on this page.';

interface Props {
  gate: string | undefined;
  caseReference: string;
  checkedAt: string | null | undefined;
}

/** Wireframe 1 card "2. Validation result". Shows only supplier-safe text, never an internal reason. */
export function ValidationResultCard({ gate, caseReference, checkedAt }: Props) {
  const held = gate === 'Validation Held';
  const needsFix = gate === 'Resubmission Required';
  const validated = gate === 'Validated';
  const draft = gate === 'Draft' || gate === undefined;
  const when = formatUtc(checkedAt);

  return (
    <section className="card" aria-labelledby="val">
      <h2 id="val">2. Validation result</h2>
      {held && (
        <div role="alert" className="mb-3 rounded-md border-2 border-dashed border-[#6b7385] bg-white px-3 py-2.5">
          {HOLD_TEXT}
        </div>
      )}
      {needsFix && (
        <div role="status" className="mb-3 rounded-md border-2 border-dashed border-[#6b7385] bg-white px-3 py-2.5">
          Some details need to be corrected and submitted again. Use Correct and resubmit on your case status page.
        </div>
      )}
      <DataTable caption={`Result of the master-data check for case ${caseReference}`} label="Validation result">
        <thead>
          <tr>
            <th scope="col">Check</th>
            <th scope="col">Result</th>
            <th scope="col">Checked</th>
          </tr>
        </thead>
        <tbody>
          {(['Duplicate and block check', 'Tax identifier validation'] as const).map((check, i) => (
            <tr key={check}>
              <th scope="row">{check}</th>
              <td>
                {validated ? (
                  <Badge tone="ok">{i === 0 ? 'No duplicate found' : 'Returned valid'}</Badge>
                ) : held || needsFix ? (
                  <Badge tone="warn">Not completed</Badge>
                ) : draft ? (
                  <Badge tone="def">Not yet checked</Badge>
                ) : (
                  <Badge tone="info">Check in progress</Badge>
                )}
              </td>
              <td>{validated || held || needsFix ? when : draft ? '–' : 'Requested'}</td>
            </tr>
          ))}
        </tbody>
      </DataTable>
      <p className="hint">
        A returned result is evidence only. Your registration moves to Validated only after the accountable owners record their outcomes.
      </p>
    </section>
  );
}
