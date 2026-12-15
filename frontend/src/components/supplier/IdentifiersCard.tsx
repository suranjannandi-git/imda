import { useId } from 'react';
import { COUNTRIES } from './supplier-api';

export interface IdentifierValues {
  legal_entity_name: string;
  tax_identifier: string;
  country_code: string;
}

/** Form state: the backend identifier fields plus a UI-only contact email that is never sent to the API. */
export interface IdentifierFormValues extends IdentifierValues {
  rep_email: string;
}

export type IdentifierErrors = Partial<Record<keyof IdentifierFormValues, string>>;

interface Props {
  values: IdentifierFormValues;
  errors?: IdentifierErrors;
  onChange: (next: IdentifierFormValues) => void;
  onSave: () => void;
  saving?: boolean;
  readOnly?: boolean;
  buttonLabel?: string;
  heading?: string;
  message?: { kind: 'error' | 'success'; text: string } | null;
  showEmail?: boolean;
}

/** Wireframe 1 card "1. Entity identifiers". */
export function IdentifiersCard({
  values,
  errors = {},
  onChange,
  onSave,
  saving = false,
  readOnly = false,
  buttonLabel = 'Save identifiers',
  heading = '1. Entity identifiers',
  message = null,
  showEmail = true,
}: Props) {
  const uid = useId();
  const id = (n: string) => `${uid}-${n}`;
  const set = (key: keyof IdentifierFormValues) => (value: string) => onChange({ ...values, [key]: value });
  const err = (key: keyof IdentifierFormValues) => (errors[key] ? `${id(key)}-e` : undefined);

  return (
    <section className="card" aria-labelledby={id('h')}>
      <h2 id={id('h')}>{heading}</h2>
      <form
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          if (!readOnly) onSave();
        }}
      >
        <label htmlFor={id('legal')}>Legal entity name</label>
        <input
          id={id('legal')}
          type="text"
          value={values.legal_entity_name}
          autoComplete="organization"
          readOnly={readOnly}
          aria-invalid={errors.legal_entity_name ? true : undefined}
          aria-describedby={`${id('legal-h')} ${err('legal_entity_name') ?? ''}`.trim()}
          onChange={(e) => set('legal_entity_name')(e.target.value)}
        />
        <p className="hint" id={id('legal-h')}>
          As on your certificate of incorporation.
        </p>
        {errors.legal_entity_name && (
          <p className="hint text-err" id={id('legal_entity_name-e')} role="alert">
            {errors.legal_entity_name}
          </p>
        )}

        <label htmlFor={id('tax')}>Tax identifier (GSTIN)</label>
        <input
          id={id('tax')}
          type="text"
          value={values.tax_identifier}
          readOnly={readOnly}
          aria-invalid={errors.tax_identifier ? true : undefined}
          aria-describedby={`${id('tax-h')} ${err('tax_identifier') ?? ''}`.trim()}
          onChange={(e) => set('tax_identifier')(e.target.value)}
        />
        <p className="hint" id={id('tax-h')}>
          15 characters. Checked against the master-data duplicate, block and tax validation.
        </p>
        {errors.tax_identifier && (
          <p className="hint text-err" id={id('tax_identifier-e')} role="alert">
            {errors.tax_identifier}
          </p>
        )}

        <label htmlFor={id('country')}>Country of registration</label>
        <select
          id={id('country')}
          value={values.country_code}
          disabled={readOnly}
          onChange={(e) => set('country_code')(e.target.value)}
        >
          {COUNTRIES.map((c) => (
            <option key={c.code} value={c.code}>
              {c.name}
            </option>
          ))}
          {!COUNTRIES.some((c) => c.code === values.country_code) && <option value={values.country_code}>{values.country_code}</option>}
        </select>

        {showEmail && (
          <>
            <label htmlFor={id('rep')}>Authorized representative email</label>
            <input
              id={id('rep')}
              type="email"
              value={values.rep_email}
              autoComplete="email"
              readOnly={readOnly}
              onChange={(e) => set('rep_email')(e.target.value)}
            />
          </>
        )}

        {message && (
          <p role={message.kind === 'error' ? 'alert' : 'status'} className={`mt-3 font-semibold ${message.kind === 'error' ? 'text-err' : 'text-ok'}`}>
            {message.text}
          </p>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          <button className="btn sec" type="submit" disabled={readOnly || saving}>
            {saving ? 'Saving…' : buttonLabel}
          </button>
        </div>
        {readOnly && <p className="hint">Identifiers are locked while your case is under review. Use Correct and resubmit on the status page to change them.</p>}
      </form>
    </section>
  );
}
