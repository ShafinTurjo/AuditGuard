import { useState } from "react";
import { apiRequest } from "../api";
import { useFetch } from "../hooks";
import type { FindingItem } from "../types";

// Mirrors the backend state machine (FR-WF-02)
const NEXT: Record<string, string[]> = {
  New: ["In Review"], "In Review": ["Confirmed", "Dismissed", "Escalated"],
  Confirmed: ["Escalated", "Resolved"], Escalated: ["Confirmed", "Resolved"], Dismissed: ["In Review"], Resolved: [],
};

export default function Findings({ role }: { role: string }) {
  const [status, setStatus] = useState("");
  const { data, error, loading, reload } = useFetch(
    () => apiRequest<FindingItem[]>(`/findings/?limit=200${status ? `&status_=${encodeURIComponent(status)}` : ""}`), [status]);
  const [actionError, setActionError] = useState<string | null>(null);
  const isReviewer = role === "Admin" || role === "Compliance Officer";

  const patch = async (id: number, body: object) => {
    setActionError(null);
    try { await apiRequest(`/findings/${id}`, { method: "PATCH", body: JSON.stringify(body) }); reload(); }
    catch (e) { setActionError((e as Error).message); }
  };
  const transition = (f: FindingItem, next: string) => {
    let comment: string | undefined;
    if (next === "Dismissed") {
      comment = window.prompt("Reason for dismissing (required):")?.trim();
      if (!comment) return;
    }
    patch(f.id, { status: next, comment });
  };
  const justify = (f: FindingItem) => {
    const text = window.prompt("Justification:", f.justification ?? "")?.trim();
    if (text) patch(f.id, { justification: text });
  };

  return (
    <div className="card">
      <div className="row"><h3 style={{ flex: 1 }}>Findings</h3>
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {Object.keys(NEXT).map((s) => <option key={s}>{s}</option>)}
        </select>
      </div>
      {actionError && <p className="err">{actionError}</p>}
      {loading ? <p>Loading…</p> : error ? <p className="err">{error}</p> : data?.length === 0 ? <p className="muted">No findings.</p> : (
        <table>
          <thead><tr><th>ID</th><th>Severity</th><th>Category</th><th>Explanation</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>{data?.map((f) => (
            <tr key={f.id}>
              <td>#{f.id}<div className="muted">{f.rule_code}</div></td>
              <td><span className={`badge sev-${f.severity}`}>{f.severity}</span></td>
              <td>{f.category}{!f.is_supported && <div className="err">unsupported</div>}</td>
              <td>{f.explanation}
                {f.citations.map((c, i) => <div key={i} className="muted">[{c.doc_id} §{c.clause}] {c.excerpt}</div>)}
                {f.justification && <div className="muted">Justification: {f.justification}</div>}</td>
              <td>{f.status}</td>
              <td>
                {isReviewer && NEXT[f.status]?.map((n) => <button key={n} className="small" onClick={() => transition(f, n)}>{n}</button>)}
                {role === "Finance Staff" && <button className="small" onClick={() => justify(f)}>Add justification</button>}
              </td>
            </tr>
          ))}</tbody>
        </table>
      )}
    </div>
  );
}
