export function TodosDataPart({ data }: { data: unknown }) {
  const items = Array.isArray(data) ? data : [];
  return (
    <section className="opendesign-data-part" aria-label="任务计划">
      {items.map((item, index) => (
        <div key={index}>{String(item)}</div>
      ))}
    </section>
  );
}
