import { Badge, GateBadge } from '../ui/Badge';
import { DataTable } from '../ui/DataTable';

const DEFERRED_GATES = [
  'Qualification completion and outcome',
  'Commercial approval',
  'Technical provisioning',
  'Authorization to receive work',
  'Vendor-code readiness and creation',
];

export function GatesTable({ registrationStatus }: { registrationStatus: string | undefined }) {
  return (
    <section className="card" aria-labelledby="gates">
      <h2 id="gates">Lifecycle gates</h2>
      <DataTable caption="Each gate is recorded on its own by its accountable owner" label="Lifecycle gates">
        <thead>
          <tr>
            <th scope="col">Gate</th>
            <th scope="col">Status</th>
            <th scope="col">Accountable owner</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Registration</th>
            <td>
              <GateBadge status={registrationStatus} />
            </td>
            <td>Supplier submits; Supplier Lifecycle and MDG validate</td>
          </tr>
          {DEFERRED_GATES.map((g) => (
            <tr key={g}>
              <th scope="row">{g}</th>
              <td>
                <Badge tone="def">Deferred, not implemented</Badge>
              </td>
              <td>–</td>
            </tr>
          ))}
        </tbody>
      </DataTable>
      <p className="hint">
        Validated needs: validation outcome returned, no open Finance/tax or Compliance/Risk action, every required field supplier-confirmed. No agent, adapter
        response, notification or ITSM closure sets it.
      </p>
    </section>
  );
}
