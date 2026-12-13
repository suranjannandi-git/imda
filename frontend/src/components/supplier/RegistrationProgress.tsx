const STEPS = ['Entity identifiers', 'Validation result', 'Review and confirm pre-filled data', 'Identity check status'];

/** Wireframe 1 step list. Before the first submission only step 1 is current; afterwards step 3 is the current step. */
export function RegistrationProgress({ gate }: { gate: string | undefined }) {
  const current = gate === 'Draft' || gate === undefined ? 0 : 2;
  return (
    <ol className="mb-4 flex list-none flex-wrap gap-2 p-0" aria-label="Registration progress">
      {STEPS.map((label, i) => {
        const suffix = i < current ? 'done' : i === current ? 'current step' : i === current + 1 ? 'next' : 'later';
        const isCurrent = i === current;
        return (
          <li
            key={label}
            aria-current={isCurrent ? 'step' : undefined}
            className={`rounded px-2.5 py-1.5 text-[0.9rem] bg-white ${isCurrent ? 'border-2 border-primary font-bold' : 'border border-line'}`}
          >
            {`${i + 1}. ${label} (${suffix})`}
          </li>
        );
      })}
    </ol>
  );
}
