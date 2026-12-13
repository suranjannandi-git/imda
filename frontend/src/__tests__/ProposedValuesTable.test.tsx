import { describe, expect, it, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ProposedValuesTable } from '../components/supplier/ProposedValuesTable';
import type { ValueRow } from '../types/supplier';

function row(id: string, label: string, state: 'proposed' | 'corrected' | 'supplier_confirmed', confirmed: boolean): ValueRow {
  return {
    label,
    confirmed,
    item: {
      information_id: id,
      case_id: 'c',
      field_key: label.toLowerCase().replace(/ /g, '_'),
      information_state: state,
      value_text: `${label} value`,
      source_type: 'uploaded_document',
      source_reference: `${label} source`,
      satisfies_required_field: confirmed,
      captured_at: '2026-12-13T09:30:00Z',
    },
  };
}

describe('ProposedValuesTable', () => {
  const rows = [row('a', 'Registered address', 'proposed', false), row('b', 'Bank account number', 'corrected', true)];

  it('renders field, value, source and state badge per row', () => {
    render(<ProposedValuesTable rows={rows} onConfirm={() => undefined} />);
    const table = screen.getByRole('table');
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Field', 'Value', 'Source', 'State', 'Your action']);
    expect(within(table).getByText('Proposed')).toBeInTheDocument();
    expect(within(table).getByText('Corrected by you')).toBeInTheDocument();
    expect(within(table).getByText('Registered address source')).toBeInTheDocument();
  });

  it('confirm checkbox calls onConfirm for an unconfirmed row; confirmed rows are checked and locked', async () => {
    const onConfirm = vi.fn();
    const user = userEvent.setup();
    render(<ProposedValuesTable rows={rows} onConfirm={onConfirm} />);
    const done = screen.getByLabelText('Confirmed after correction');
    expect(done).toBeChecked();
    expect(done).toBeDisabled();
    await user.click(screen.getByLabelText('Confirm registered address'));
    expect(onConfirm).toHaveBeenCalledWith(rows[0]);
  });

  it('disables every checkbox while a confirmation is in flight', () => {
    render(<ProposedValuesTable rows={rows} busyId="a" onConfirm={() => undefined} />);
    expect(screen.getByLabelText('Confirm registered address')).toBeDisabled();
  });
});
