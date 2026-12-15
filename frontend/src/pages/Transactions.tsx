import { ChangeEvent, useState } from "react";
import { apiRequest } from "../api";
import { useFetch } from "../hooks";
import type { TransactionItem, UploadResult } from "../types";

export default function Transactions({ role }: { role: string }) {
  const { data, error, loading, reload } = useFetch(() => apiRequest<TransactionItem[]>("/transactions/?limit=100"));
  const [result, setResult] = useState<UploadResult | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const canUpload = ["Admin", "Compliance Officer", "Finance Staff"].includes(role);

  const onFile = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true); setResult(null); setUploadError(null);
    const form = new FormData();
    form.append("file", file);
    try { setResult(await apiRequest<UploadResult>("/ingest/transactions", { method: "POST", body: form })); reload(); }
    catch (err) { setUploadError((err as Error).message); }
    finally { setBusy(false); e.target.value = ""; }
  };

  return (
    <>
      {canUpload && (
        <div className="card">
          <h3>Upload transactions (CSV / XLSX)</h3>
          <p className="muted">Required columns: tx_ref, tx_date, amount, category. Optional: currency, description, vendor, employee_code, department.</p>
          <input type="file" accept=".csv,.xlsx" onChange={onFile} disabled={busy} />
          {uploadError && <p className="err">{uploadError}</p>}
          {result && (
            <div>
              <p className="ok">Inserted {result.inserted} of {result.total_rows} rows · {result.rejected} rejected · {result.new_vendors_created} new vendors</p>
              {result.rejected_rows.length > 0 && (
                <table><thead><tr><th>Row</th><th>Reason</th></tr></thead>
                  <tbody>{result.rejected_rows.map((r) => <tr key={r.row}><td>{r.row}</td><td>{r.reason}</td></tr>)}</tbody></table>
              )}
            </div>
          )}
        </div>
      )}
      <div className="card">
        <h3>Transactions</h3>
        {loading ? <p>Loading…</p> : error ? <p className="err">{error}</p> : (
          <table>
            <thead><tr><th>Ref</th><th>Date</th><th>Category</th><th>Amount</th><th>Description</th><th>Source</th></tr></thead>
            <tbody>{data?.map((t) => (
              <tr key={t.id}><td>{t.tx_ref}</td><td>{t.tx_date}</td><td>{t.category}</td>
                <td>{Number(t.amount).toLocaleString()} {t.currency}</td><td>{t.description}</td>
                <td className="muted">{t.source_file}{t.source_row ? `#${t.source_row}` : ""}</td></tr>
            ))}</tbody>
          </table>
        )}
      </div>
    </>
  );
}
