export interface Filters {
  status: string;
  owner: string;
  olderThanHours: number;
}

export const NO_FILTERS: Filters = { status: '', owner: '', olderThanHours: 0 };

const STATUSES = ['Validation Held', 'Resubmission Required', 'Submitted'];
const OWNERS = ['Compliance/Risk queue', 'Finance/tax queue', 'Procurement Operations', 'Supplier', 'Operations', 'System owner'];
const AGES: ReadonlyArray<{ label: string; hours: number }> = [
  { label: 'Any time', hours: 0 },
  { label: '1 day', hours: 24 },
  { label: '3 days', hours: 72 },
  { label: '7 days', hours: 168 },
];

export function ControlRoomFilters({ value, onChange, onApply }: { value: Filters; onChange: (next: Filters) => void; onApply: () => void }) {
  return (
    <section className="card" aria-labelledby="flt">
      <h2 id="flt">Filter cases</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onApply();
        }}
      >
        <fieldset>
          <legend>Choose filters</legend>
          <div className="filters">
            <div>
              <label htmlFor="f1">Status</label>
              <select id="f1" value={value.status} onChange={(e) => onChange({ ...value, status: e.target.value })}>
                <option value="">All unresolved</option>
                {STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="f2">Pending owner</label>
              <select id="f2" value={value.owner} onChange={(e) => onChange({ ...value, owner: e.target.value })}>
                <option value="">All owners</option>
                {OWNERS.map((o) => (
                  <option key={o} value={o}>
                    {o}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="f3">Pending longer than</label>
              <select id="f3" value={value.olderThanHours} onChange={(e) => onChange({ ...value, olderThanHours: Number(e.target.value) })}>
                {AGES.map((a) => (
                  <option key={a.hours} value={a.hours}>
                    {a.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="row">
            <button className="btn" type="submit">
              Apply filters
            </button>
          </div>
        </fieldset>
      </form>
    </section>
  );
}
