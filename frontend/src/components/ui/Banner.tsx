import { cx } from '../../lib/utils';

export type BannerKind = 'info' | 'warn' | 'agent';

const KINDS: Record<BannerKind, string> = {
  info: 'border-primary bg-info-bg',
  warn: 'border-warn-edge bg-warn-bg',
  agent: 'border-agent bg-agent-bg',
};

export function Banner({
  kind = 'info',
  role = 'status',
  children,
}: {
  kind?: BannerKind;
  role?: 'status' | 'alert';
  children: React.ReactNode;
}) {
  return (
    <div role={role} className={cx('mb-4 rounded-r-md border-l-[6px] px-3 py-2.5', KINDS[kind])}>
      {children}
    </div>
  );
}
