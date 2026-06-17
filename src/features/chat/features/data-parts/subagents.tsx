export function SubagentsDataPart({ data }: { data: unknown }) {
  const items = Array.isArray(data) ? data : [];
  return (
    <section className="opendesign-data-part" aria-label="子代理状态">
      {items.length === 0
        ? "暂无子代理"
        : items.map((item, index) => (
            <div key={index}>
              {typeof item === "object" && item !== null && "name" in item
                ? `${String((item as { name: unknown }).name)} ${"status" in item ? String((item as { status: unknown }).status) : ""}`.trim()
                : String(item)}
            </div>
          ))}
    </section>
  );
}
