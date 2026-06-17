export function ToolFallback({ name, status }: { name: string; status: string }) {
  return (
    <section className="opendesign-tool-card" aria-label={`工具 ${name}`}>
      <strong>{name}</strong>
      <span>{status}</span>
    </section>
  );
}
