import { apiRequest } from "../api";
import { useFetch } from "../hooks";
import type { DashboardSummary } from "../types";

const Stat = ({ label, value }: { label: string; value: string | number }) => (
  <div className="card stat"><b>{value}</b><span>{label}</span></div>
);
const Breakdown = ({ title, data }: { title: string; data: Record<string, number> }) => (
  <div className="card"><h4>{title}</h4>
    {Object.keys(data).length === 0 ? <p className="muted">No data</p> :
      <table><tbody>{Object.entries(data).map(([k, v]) => <tr key={k}><td>{k}</td><td>{v}</td></tr>)}</tbody></table>}
  </div>
);

export default function Dashboard() {
  const { data, error, loading } = useFetch(() => apiRequest<DashboardSummary>("/dashboard/summary"));
  if (loading) return <p>Loading…</p>;
  if (error || !data) return <p className="err">{error}</p>;
  const amounts = Object.entries(data.transaction_amount_by_currency).map(([c, a]) => `${Number(a).toLocaleString()} ${c}`).join(" · ") || "—";
  return (
    <>
      <div className="grid">
        <Stat label="Transactions" value={data.total_transactions} />
        <Stat label="Invoices" value={data.total_invoices} />
        <Stat label="Vendors" value={data.total_vendors} />
        <Stat label="Findings" value={data.total_findings} />
        <Stat label="False-positive rate" value={`${(data.false_positive_rate * 100).toFixed(1)}%`} />
      </div>
      <div className="card"><span className="muted">Total amount: </span><b>{amounts}</b></div>
      <div className="grid">
        <Breakdown title="By severity" data={data.findings_by_severity} />
        <Breakdown title="By status" data={data.findings_by_status} />
        <Breakdown title="By category" data={data.findings_by_category} />
      </div>
    </>
  );
}
