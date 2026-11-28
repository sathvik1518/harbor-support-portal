import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ErrorMsg, Loading, label, useLoad } from "../components";
import { TicketTable } from "./Tickets";

export function Dashboard() {
  const { data, error, loading } = useLoad(() => api("/stats"));
  const recent = useLoad(() => api("/tickets?status=open"));
  return (
    <>
      <div className="page-head"><div><h1>Dashboard</h1><p>Where the queue stands right now.</p></div></div>
      <ErrorMsg error={error} />
      {loading ? <Loading /> : data && (
        <div className="kpis">
          {Object.entries(data.by_status).map(([s, n]) => (
            <Link key={s} to={`/staff/queue?status=${s}`} className="kpi"><b>{n}</b><span>{label(s)}</span></Link>
          ))}
          <div className="kpi alert-kpi"><b>{data.unassigned}</b><span>Unassigned, active</span></div>
          <div className="kpi"><b>{data.mine}</b><span>Assigned to me</span></div>
        </div>
      )}
      <div className="section-title" style={{ marginTop: 32 }}><h2>Waiting for a first reply</h2><Link to="/staff/queue">Open the queue</Link></div>
      {recent.loading ? <Loading /> : <TicketTable tickets={recent.data.slice(0, 5)} showCustomer />}
    </>
  );
}

export function Queue() {
  const [status, setStatus] = useState(new URLSearchParams(location.search).get("status") || "");
  const [mine, setMine] = useState(false);
  const [q, setQ] = useState("");
  const { data, error, loading } = useLoad(
    () => api(`/tickets?${new URLSearchParams({ ...(status && { status }), ...(mine && { mine: "true" }), ...(q && { q }) })}`),
    [status, mine, q]
  );
  return (
    <>
      <div className="page-head"><div><h1>Ticket queue</h1><p>Newest activity first.</p></div></div>
      <div className="toolbar">
        <input aria-label="Search tickets" placeholder="Search subject or description…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select aria-label="Filter by status" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option><option value="open">Open</option><option value="in_progress">In progress</option>
          <option value="resolved">Resolved</option><option value="closed">Closed</option>
        </select>
        <label className="inline"><input type="checkbox" checked={mine} onChange={(e) => setMine(e.target.checked)} /> Assigned to me</label>
      </div>
      <ErrorMsg error={error} />
      {loading && !data ? <Loading /> : data && <TicketTable tickets={data} showCustomer />}
    </>
  );
}
