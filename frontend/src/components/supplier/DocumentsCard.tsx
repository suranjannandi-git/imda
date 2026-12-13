import { useId, useRef, useState } from 'react';
import { formatUtc } from '../../lib/utils';
import type { EvidenceReference } from '../../types/supplier';
import { errorMessage, uploadEvidence } from './supplier-api';

interface Props {
  caseId: string;
  evidence: EvidenceReference[];
  onUploaded: () => Promise<void>;
}

/** Wireframe 1 "Documents" card: upload metadata (SHA-256 computed in the browser) and the uploaded list. */
export function DocumentsCard({ caseId, evidence, onUploaded }: Props) {
  const uid = useId();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: 'error' | 'success'; text: string } | null>(null);

  async function onFile(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    setMessage(null);
    try {
      await uploadEvidence(caseId, file);
      setMessage({ kind: 'success', text: `${file.name} uploaded.` });
      await onUploaded();
    } catch (e: unknown) {
      setMessage({ kind: 'error', text: errorMessage(e, 'The document could not be uploaded.') });
    } finally {
      setBusy(false);
      if (input.current) input.current.value = '';
    }
  }

  return (
    <section className="card" aria-labelledby="docs">
      <h2 id="docs">Documents</h2>
      <label htmlFor={`${uid}-file`}>Upload a document</label>
      <input
        id={`${uid}-file`}
        ref={input}
        type="file"
        disabled={busy}
        aria-describedby={`${uid}-h`}
        className="w-full rounded border border-[#6b7385] bg-white p-2"
        onChange={(e) => void onFile(e.target.files?.[0])}
      />
      <p className="hint" id={`${uid}-h`}>
        Certificate of incorporation, cancelled cheque or tax certificate. Files are checked and read to propose values.
      </p>
      {busy && (
        <p role="status" className="hint">
          Uploading…
        </p>
      )}
      {message && (
        <p role={message.kind === 'error' ? 'alert' : 'status'} className={`mt-2 font-semibold ${message.kind === 'error' ? 'text-err' : 'text-ok'}`}>
          {message.text}
        </p>
      )}
      {evidence.length === 0 ? (
        <p className="mt-3">No documents uploaded yet.</p>
      ) : (
        <ul className="mt-3 list-disc pl-6">
          {evidence.map((e) => (
            <li key={e.evidence_id}>{`${e.original_file_name ?? e.source_reference} – uploaded ${formatUtc(e.created_at).replace(/, \d\d:\d\d UTC$/, '')}`}</li>
          ))}
        </ul>
      )}
    </section>
  );
}
