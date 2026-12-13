import type { ReportData } from './staff-api';

export function OutcomeReportCard({ report }: { report: ReportData | null }) {
  return (
    <section className="card" aria-labelledby="rep">
      <h2 id="rep">Outcome report</h2>
      {report === null ? (
        <p className="hint">The outcome report is not available for your role.</p>
      ) : (
        <>
          <p className="hint">Registration cases only</p>
          <dl className="kv">
            {report.results.flatMap((r) =>
              r.groups.map((g) => (
                <div key={`${r.definition.measure_key}-${g.label}`} className="contents">
                  <dt>{g.label}</dt>
                  <dd>
                    {g.value}
                    {g.unit ? ` ${g.unit}` : ''}
                  </dd>
                </div>
              )),
            )}
          </dl>
          <h3>Measure definitions</h3>
          <ul className="hint list-disc pl-5">
            {report.definitions.map((d) => (
              <li key={d.measure_key}>
                <strong>{d.measure_name}:</strong> {d.definition_text}
              </li>
            ))}
          </ul>
          <p className="hint">No target is shown. Targets await owner-defined baselines.</p>
        </>
      )}
    </section>
  );
}
