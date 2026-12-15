import { FormEvent, useState } from "react";
import { apiRequest } from "../api";
import { useFetch } from "../hooks";
import type { InvoiceItem, Vendor } from "../types";

export default function Invoices() {
  const invoices = useFetch(() => apiRequest<InvoiceItem[]>("/invoices/?limit=100"));
  const vendors = useFetch(() => apiRequest<Vendor[]>("/vendors/?limit=500"));
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    for (const [k, v] of Array.from(data.entries())) if (v === "") data.delete(k);  // empty = let OCR fill it
    setBusy(true); setMsg(null);
    try {
      await apiRequest("/ingest/invoices", { method: "POST", body: data });
      setMsg({ ok: true, text: "Invoice ingested" }); form.reset(); invoices.reload();
    } catch (err) { setMsg({ ok: false, text: (err as Error).message }); }
    finally { setBusy(false); }
  };

  return (
    <>
      <form className="card" onSubmit={submit}>
        <h3>Upload invoice (PDF / PNG / JPEG)</h3>
        <p className="muted">Fields left blank are read from the file by OCR; fill them to correct or override.</p>
        <div className="row">
          <input type="file" name="file" accept=".pdf,.png,.jpg,.jpeg" required />
          <select name="vendor_id" required defaultValue="">
            <option value="" disabled>Vendor…</option>
            {vendors.data?.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
          </select>
          <input name="invoice_number" placeholder="Invoice no." />
          <input name="invoice_date" type="date" />
          <input name="subtotal" placeholder="Subtotal" />
          <input name="vat_amount" placeholder="VAT" />
          <input name="total_amount" placeholder="Total" />
          <button className="primary" disabled={busy}>{busy ? "Uploading…" : "Upload"}</button>
        </div>
        {msg && <p className={msg.ok ? "ok" : "err"}>{msg.text}</p>}
      </form>
      <div className="card">
        <h3>Invoices</h3>
        {invoices.loading ? <p>Loading…</p> : invoices.error ? <p className="err">{invoices.error}</p> : (
          <table>
            <thead><tr><th>No.</th><th>Vendor</th><th>Date</th><th>Subtotal</th><th>VAT</th><th>Total</th></tr></thead>
            <tbody>{invoices.data?.map((i) => (
              <tr key={i.id}><td>{i.invoice_number}</td><td>{i.vendor_id}</td><td>{i.invoice_date}</td>
                <td>{i.subtotal}</td><td>{i.vat_amount}</td><td>{i.total_amount} {i.currency}</td></tr>
            ))}</tbody>
          </table>
        )}
      </div>
    </>
  );
}
