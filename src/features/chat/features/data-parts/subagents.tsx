export function SubagentsDataPart({ data }: { data: unknown }) {
  return (
    <section className="opendesign-data-part" aria-label="子代理状态">
      {JSON.stringify(data)}
    </section>
  );
}
