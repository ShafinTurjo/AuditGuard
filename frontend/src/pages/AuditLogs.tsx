import { useState } from "react";
import { apiRequest } from "../api";
import { useFetch } from "../hooks";
import type { AuditLogItem } from "../types";

interface Verify { valid: boolean; entries_checked: number; head_hash?: string; broken_at_id?: number; reason?: string }

export default function AuditLogs() {
  const { data, error, loading } = useFetch(() => apiRequest<AuditLogItem[]>("/audit-log/?limit=200"));
  const [verify, setVerify] = useState<Verify | null>(null);
  const [verr, setVerr] = useState<string | null>(null);

  const run = async () => {
    setVerr(null);
    try { setVerify(await apiRequest<Verify>("/audit-log/verify")); } catch (e) { setVerr((e as Error).message); }
  };

  return (
    <div className="card">
      <div className="row"><h3 style={{ flex: 1 }}>Audit log</h3><button className="primary" onClick={run}>Verify hash chain</button></div>
      {verr && <p className="err">{verr}</p>}
      {verify && (verify.valid
        ? <p className="ok">Chain intact — {verify.entries_checked} entries. Head: <code>{verify.head_hash}</code></p>
        : <p className="err">Chain BROKEN at entry #{verify.broken_at_id} ({verify.reason})</p>)}
      {loading ? <p>Loading…</p> : error ? <p className="err">{error}</p> : (
        <table>
          <thead><tr><th>#</th><th>Time</th><th>Actor</th><th>Action</th><th>Entity</th><th>Hash</th></tr></thead>
          <tbody>{data?.map((l) => (
            <tr key={l.id}><td>{l.id}</td><td>{new Date(l.created_at).toLocaleString()}</td><td>{l.actor_id ?? "—"}</td>
              <td>{l.action}</td><td>{l.entity_type}:{l.entity_id}</td><td><code>{l.entry_hash.slice(0, 12)}…</code></td></tr>
          ))}</tbody>
        </table>
      )}
    </div>
  );
}
