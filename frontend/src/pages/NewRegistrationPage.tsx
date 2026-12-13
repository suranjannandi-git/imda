import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Layout } from '../components/layout/Layout';
import { IdentifiersCard, type IdentifierErrors, type IdentifierFormValues } from '../components/supplier/IdentifiersCard';
import { errorMessage, newKey, submitRegistration } from '../components/supplier/supplier-api';
import { Banner } from '../components/ui/Banner';
import { apiClient } from '../lib/api-client';
import type { OnboardingCase } from '../types/case';

/** Design-missing screen: reuses the wireframe-1 "1. Entity identifiers" card to create a case and submit it. */
export function NewRegistrationPage() {
  const navigate = useNavigate();
  const [values, setValues] = useState<IdentifierFormValues>({ legal_entity_name: '', tax_identifier: '', country_code: 'IN', rep_email: '' });
  const [errors, setErrors] = useState<IdentifierErrors>({});
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ kind: 'error' | 'success'; text: string } | null>(null);
  // A created case and the keys survive a failed submission so a retry never creates a second case.
  const created = useRef<{ caseId: string; createKey: string; submitKey: string } | null>(null);
  const keys = useRef({ createKey: newKey('case-create'), submitKey: newKey('submit') });

  async function save() {
    const next: IdentifierErrors = {};
    if (!values.legal_entity_name.trim()) next.legal_entity_name = 'Enter the legal entity name.';
    if (!values.tax_identifier.trim()) next.tax_identifier = 'Enter the tax identifier.';
    else if (values.tax_identifier.trim().length > 60) next.tax_identifier = 'The tax identifier is too long.';
    setErrors(next);
    if (Object.keys(next).length > 0) return;

    setSaving(true);
    setMessage(null);
    const body = {
      legal_entity_name: values.legal_entity_name.trim(),
      tax_identifier: values.tax_identifier.trim(),
      country_code: values.country_code,
    };
    try {
      if (!created.current) {
        const kase = await apiClient.post<OnboardingCase>('/cases', body, { idempotencyKey: keys.current.createKey });
        created.current = { caseId: kase.case_id, ...keys.current };
      }
      await submitRegistration(created.current.caseId, body, created.current.submitKey);
      navigate(`/supplier/cases/${created.current.caseId}/registration`);
    } catch (e: unknown) {
      setMessage({ kind: 'error', text: errorMessage(e, 'The registration could not be started.') });
      setSaving(false);
    }
  }

  return (
    <Layout>
      <h1>Start a new registration</h1>
      <p className="mb-4 text-muted">Registration is not qualification, approval, access or work authorization.</p>
      <Banner>
        <strong>Next action for you:</strong> enter your entity identifiers. We create your case and check them before you review any pre-filled values.
      </Banner>
      <div className="max-w-[640px]">
        <IdentifiersCard
          values={values}
          errors={errors}
          onChange={setValues}
          onSave={() => void save()}
          saving={saving}
          buttonLabel="Save identifiers"
          message={message}
        />
      </div>
    </Layout>
  );
}
