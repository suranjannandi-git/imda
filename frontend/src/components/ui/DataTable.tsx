/** Scrollable table region matching the wireframe `.tablewrap` pattern (keyboard focusable, labelled). */
export function DataTable({
  caption,
  label,
  children,
}: {
  caption: string;
  label?: string;
  children: React.ReactNode;
}) {
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={`${label ?? caption}, scrolls sideways on narrow screens`}>
      <table>
        <caption>{caption}</caption>
        {children}
      </table>
    </div>
  );
}
