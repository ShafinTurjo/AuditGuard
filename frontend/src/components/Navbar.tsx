export type PageKey = "dashboard" | "transactions" | "invoices" | "findings" | "audit";

const PAGES: { key: PageKey; label: string; roles: string[] }[] = [
  { key: "dashboard", label: "Dashboard", roles: ["Admin", "Compliance Officer", "Auditor", "Executive"] },
  { key: "transactions", label: "Transactions", roles: ["Admin", "Compliance Officer", "Auditor", "Finance Staff"] },
  { key: "invoices", label: "Invoices", roles: ["Admin", "Compliance Officer", "Auditor", "Finance Staff"] },
  { key: "findings", label: "Findings", roles: ["Admin", "Compliance Officer", "Auditor", "Finance Staff"] },
  { key: "audit", label: "Audit Log", roles: ["Admin", "Compliance Officer", "Auditor"] },
];

export const pagesFor = (role: string) => PAGES.filter((p) => p.roles.includes(role));

interface Props { activePage: PageKey; onSelectPage: (p: PageKey) => void; role: string; email: string; onLogout: () => void }

export default function Navbar({ activePage, onSelectPage, role, email, onLogout }: Props) {
  return (
    <nav>
      <strong style={{ marginRight: 12 }}>Compliance Copilot</strong>
      {pagesFor(role).map((p) => (
        <button key={p.key} className={p.key === activePage ? "active" : ""} onClick={() => onSelectPage(p.key)}>{p.label}</button>
      ))}
      <span className="spacer" />
      <small>{email} · {role}</small>
      <button onClick={onLogout}>Logout</button>
    </nav>
  );
}
