// The Admin page's small parts: a headline figure, a row of the profit and loss, a fact in the grid.

export function Head({ label, value, note, warn = false }: { label: string; value: string; note: string; warn?: boolean }) {
  return (
    <div className="bk-head">
      <p className="bk-head-k">{label}</p>
      <p className="bk-head-v">{value}</p>
      <p className={`bk-head-n${warn ? " warn" : ""}`}>{note}</p>
    </div>
  );
}

export function Row({ k, v, note, strong = false }: { k: string; v: string; note?: string; strong?: boolean }) {
  return (
    <tr className={strong ? "strong" : undefined}>
      <th scope="row">{k}{note && <span className="bk-note">{note}</span>}</th>
      <td>{v}</td>
    </tr>
  );
}

export function Fact({ k, v, note }: { k: string; v: string; note?: string }) {
  return (
    <div className="bk-fact">
      <dt>{k}</dt>
      <dd><span className="bk-fact-v">{v}</span>{note && <span className="bk-note">{note}</span>}</dd>
    </div>
  );
}
