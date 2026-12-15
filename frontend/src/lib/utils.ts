const ROLE_LABELS: Record<string, string> = {
  supplier_user: 'supplier user',
  procurement_coordinator: 'Procurement coordinator',
  finance_tax_reviewer: 'Finance/tax reviewer',
  compliance_risk_reviewer: 'Compliance/Risk reviewer',
  operations_user: 'Operations (control-room user)',
  system_owner: 'System owner',
  audit_reviewer: 'Audit reviewer',
  administrator: 'Administrator',
};

export function roleLabel(baseRole: string): string {
  return ROLE_LABELS[baseRole] ?? baseRole.replace(/_/g, ' ');
}

export function isSupplierRole(baseRole: string): boolean {
  return baseRole === 'supplier_user';
}

export function cx(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(' ');
}

export function formatUtc(value: string | null | undefined): string {
  if (!value) return '–';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  const date = d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC' });
  const time = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'UTC' });
  return `${date}, ${time} UTC`;
}
