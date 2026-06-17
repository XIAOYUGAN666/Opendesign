export function TodosDataPart({ data }: { data: unknown }) {
  const items = Array.isArray(data) ? data : [];
  return (
    <section className="opendesign-data-part" aria-label="任务计划">
      {items.map((item, index) => (
        <div key={index}>
          {typeof item === "object" && item !== null && "content" in item
            ? `${String((item as { content: unknown }).content)} ${"status" in item ? String((item as { status: unknown }).status) : ""}`.trim()
            : String(item)}
        </div>
      ))}
    </section>
  );
}
