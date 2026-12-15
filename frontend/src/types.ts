export interface Session { access_token: string; role: string; email: string; full_name: string }
export interface DashboardSummary {
  total_transactions: number; transaction_amount_by_currency: Record<string, string>; total_invoices: number;
  total_vendors: number; total_findings: number; findings_by_severity: Record<string, number>;
  findings_by_status: Record<string, number>; findings_by_category: Record<string, number>; false_positive_rate: number;
}
export interface TransactionItem {
  id: number; tx_ref: string; tx_date: string; amount: string; currency: string; category: string;
  description?: string | null; source_file?: string | null; source_row?: number | null;
}
export interface InvoiceItem {
  id: number; invoice_number: string; vendor_id: number; invoice_date: string; subtotal: string;
  vat_amount: string; tds_amount: string; total_amount: string; currency: string;
}
export interface Vendor { id: number; name: string; is_approved: boolean; tax_id_masked?: string | null }
export interface Citation { doc_id: string; clause: string; excerpt: string }
export interface FindingItem {
  id: number; severity: string; category: string; status: string; explanation: string; source: string;
  rule_code?: string | null; is_supported: boolean; citations: Citation[]; justification?: string | null;
  recommended_action?: string | null; created_at: string;
}
export interface AuditLogItem {
  id: number; actor_id?: number | null; action: string; entity_type: string; entity_id: string;
  entry_hash: string; created_at: string;
}
export interface UploadResult {
  inserted: number; rejected: number; total_rows: number; new_vendors_created: number;
  rejected_rows: { row: number; reason: string }[];
}
