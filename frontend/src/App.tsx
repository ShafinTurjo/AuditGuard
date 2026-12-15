import { useState } from "react";
import { getSession, setSession } from "./api";
import Navbar, { PageKey, pagesFor } from "./components/Navbar";
import AuditLogs from "./pages/AuditLogs";
import Dashboard from "./pages/Dashboard";
import Findings from "./pages/Findings";
import Invoices from "./pages/Invoices";
import Login from "./pages/Login";
import Transactions from "./pages/Transactions";
import type { Session } from "./types";

export default function App() {
  const [session, setSess] = useState<Session | null>(getSession());
  const [page, setPage] = useState<PageKey | null>(null);

  if (!session) {
    return <Login onSuccess={(s) => { setSession(s); setSess(s); setPage(null); }} />;
  }
  const allowed = pagesFor(session.role);
  const active = page && allowed.some((p) => p.key === page) ? page : allowed[0]?.key ?? "findings";
  const logout = () => { setSession(null); setSess(null); };

  return (
    <>
      <Navbar activePage={active} onSelectPage={setPage} role={session.role} email={session.email} onLogout={logout} />
      <main>
        {active === "dashboard" && <Dashboard />}
        {active === "transactions" && <Transactions role={session.role} />}
        {active === "invoices" && <Invoices />}
        {active === "findings" && <Findings role={session.role} />}
        {active === "audit" && <AuditLogs />}
      </main>
    </>
  );
}
