import { useId, useState } from 'react';
import type { ValueRow } from '../../types/supplier';

interface Props {
  rows: ValueRow[];
  busy?: boolean;
  disabled?: boolean;
  onCorrect: (row: ValueRow, newValue: string) => Promise<void>;
}

/** Wireframe 1 "Correct a value (optional)" fieldset. */
export function CorrectValueFieldset({ rows, busy = false, disabled = false, onCorrect }: Props) {
  const uid = useId();
  const [fieldKey, setFieldKey] = useState('');
  const [value, setValue] = useState('');
  const [error, setError] = useState<string | null>(null);
  const candidates = rows.filter((r) => !r.confirmed);

  async function save() {
    const row = candidates.find((r) => r.item.field_key === fieldKey);
    if (!row) {
      setError('Choose a field to correct.');
      return;
    }
    if (!value.trim()) {
      setError('Enter the new value.');
      return;
    }
    setError(null);
    await onCorrect(row, value.trim());
    setFieldKey('');
    setValue('');
  }

  return (
    <fieldset className="mt-3 rounded border border-line px-3 pb-3 pt-1">
      <legend className="px-1 font-bold">Correct a value (optional)</legend>
      <label htmlFor={`${uid}-f`}>Field to correct</label>
      <select id={`${uid}-f`} value={fieldKey} disabled={disabled || busy} onChange={(e) => setFieldKey(e.target.value)}>
        <option value="">Choose a field to correct</option>
        {candidates.map((r) => (
          <option key={r.item.field_key} value={r.item.field_key}>
            {r.label}
          </option>
        ))}
      </select>
      <label htmlFor={`${uid}-v`}>New value</label>
      <input
        id={`${uid}-v`}
        type="text"
        value={value}
        disabled={disabled || busy}
        aria-describedby={`${uid}-h`}
        onChange={(e) => setValue(e.target.value)}
      />
      <p className="hint" id={`${uid}-h`}>
        Your earlier value and the proposed value are kept in the history. A correction does not replace them.
      </p>
      {error && (
        <p role="alert" className="mt-2 font-semibold text-err">
          {error}
        </p>
      )}
      <div className="mt-3">
        <button type="button" className="btn sec" disabled={disabled || busy} onClick={() => void save()}>
          Save correction
        </button>
      </div>
    </fieldset>
  );
}
