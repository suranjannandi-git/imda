import { cx } from '../../lib/utils';

export type BadgeTone = 'ok' | 'warn' | 'err' | 'info' | 'agent' | 'def';

const TONES: Record<BadgeTone, string> = {
  ok: 'bg-ok-bg text-ok',
  warn: 'bg-warn-bg text-warn',
  err: 'bg-err-bg text-err',
  info: 'bg-info-bg text-info',
  agent: 'bg-agent-bg text-agent',
  def: 'bg-def-bg text-def',
};

export function Badge({ tone, children }: { tone: BadgeTone; children: React.ReactNode }) {
  return (
    <span className={cx('inline-block whitespace-nowrap rounded-xl border border-current px-2 py-0.5 text-[0.8rem] font-semibold', TONES[tone])}>
      {children}
    </span>
  );
}

/** Registration gate status to badge tone. The label always carries the state in text. */
export function gateTone(status: string | undefined): BadgeTone {
  switch (status) {
    case 'Validated':
      return 'ok';
    case 'Validation Held':
      return 'err';
    case 'Resubmission Required':
      return 'warn';
    case 'Submitted':
    case 'Draft':
      return 'info';
    default:
      return 'def';
  }
}

export function GateBadge({ status }: { status: string | undefined }) {
  return <Badge tone={gateTone(status)}>{status ?? 'Not available'}</Badge>;
}
