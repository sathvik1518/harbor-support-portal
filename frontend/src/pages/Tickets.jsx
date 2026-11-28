import { useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { api, download } from "../api";
import { isStaff, useAuth } from "../auth";
import { Avatar, ErrorMsg, fmt, Loading, PriorityBadge, StatusBadge, useLoad } from "../components";

const MAX_MB = 5;
const ACCEPT = ".png,.jpg,.jpeg,.pdf,.docx,.txt";

export function MyTickets() {
  const { data, error, loading } = useLoad(() => api("/tickets"));
  return (
    <>
      <div className="page-head">
        <div><h1>My tickets</h1><p>Everything you have sent to support.</p></div>
        <Link className="btn" to="/tickets/new">New ticket</Link>
      </div>
      <ErrorMsg error={error} />
      {loading ? <Loading /> : <TicketTable tickets={data} />}
    </>
  );
}

export function TicketTable({ tickets, showCustomer }) {
  if (!tickets.length) return <div className="table-wrap"><p className="empty">No tickets to show.</p></div>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>#</th><th>Subject</th>{showCustomer && <th>Customer</th>}<th>Status</th><th>Priority</th>
            {showCustomer && <th>Assigned to</th>}<th>Updated</th>
          </tr>
        </thead>
        <tbody>
          {tickets.map((t) => (
            <tr key={t.id}>
              <td className="id num">{t.id}</td>
              <td><Link to={`/tickets/${t.id}`}>{t.subject}</Link></td>
              {showCustomer && <td>{t.customer.name}</td>}
              <td><StatusBadge status={t.status} /></td>
              <td><PriorityBadge priority={t.priority} /></td>
              {showCustomer && <td>{t.assignee?.name || <span className="muted">Unassigned</span>}</td>}
              <td className="muted">{fmt(t.updated_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Client-side check for a friendlier message. The server repeats every check; it is the real guard. */
function checkFile(file) {
  const ext = "." + file.name.split(".").pop().toLowerCase();
  if (!ACCEPT.split(",").includes(ext)) return `${file.name}: type not allowed (${ACCEPT})`;
  if (file.size > MAX_MB * 1024 * 1024) return `${file.name}: larger than ${MAX_MB} MB`;
  if (file.size === 0) return `${file.name}: file is empty`;
  return "";
}

async function uploadAll(ticketId, files) {
  const failed = [];
  for (const file of files) {
    const form = new FormData();
    form.append("file", file);
    try { await api(`/tickets/${ticketId}/attachments`, { method: "POST", form }); }
    catch (e) { failed.push(`${file.name}: ${e.message}`); }
  }
  return failed;
}

export function NewTicket() {
  const nav = useNavigate();
  const [f, setF] = useState({ subject: "", description: "", priority: "medium" });
  const [files, setFiles] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  function pick(e) {
    const chosen = [...e.target.files];
    const bad = chosen.map(checkFile).find(Boolean);
    setError(bad || "");
    setFiles(bad ? [] : chosen);
    if (bad) e.target.value = "";
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const t = await api("/tickets", { method: "POST", body: f });
      const failed = await uploadAll(t.id, files);
      // the ticket exists either way; tell the user which files were refused
      nav(`/tickets/${t.id}`, { state: failed.length ? { notice: "Ticket created, but some files were rejected: " + failed.join("; ") } : null });
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <>
      <p className="crumbs"><Link to="/tickets">My tickets</Link> / New</p>
      <form className="panel form-panel" onSubmit={submit}>
        <h1>Contact support</h1>
        <p className="muted">The more detail you give, the faster we can help.</p>
        <label>Subject<input value={f.subject} onChange={set("subject")} required minLength={3} maxLength={200} /></label>
        <label>Describe the problem<textarea rows={7} value={f.description} onChange={set("description")} required minLength={3} maxLength={5000} /></label>
        <label>Priority
          <select value={f.priority} onChange={set("priority")}>
            <option value="low">Low – a question</option><option value="medium">Medium – something is not working</option><option value="high">High – I am blocked</option>
          </select>
        </label>
        <label>Attachments (optional)<input type="file" multiple accept={ACCEPT} onChange={pick} /></label>
        <p className="hint">PNG, JPG, PDF, DOCX or TXT, up to {MAX_MB} MB each.</p>
        <ErrorMsg error={error} />
        <div className="row" style={{ marginTop: 18 }}>
          <button className="btn" disabled={busy}>{busy ? "Submitting…" : "Submit ticket"}</button>
          <Link className="btn ghost" to="/tickets">Cancel</Link>
        </div>
      </form>
    </>
  );
}

export function TicketDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const notice = useLocation().state?.notice; // set when a file was rejected during ticket creation
  const staff = isStaff(user);
  const { data: t, error, loading, reload } = useLoad(() => api(`/tickets/${id}`), [id]);
  const agents = useLoad(() => (staff ? api("/agents") : Promise.resolve([])), [staff]);
  const [body, setBody] = useState("");
  const [internal, setInternal] = useState(false);
  const [sending, setSending] = useState(false);
  const [msg, setMsg] = useState("");

  async function run(fn) {
    setMsg("");
    try { await fn(); reload(); } catch (e) { setMsg(e.message); }
  }
  const patch = (changes) => run(() => api(`/tickets/${id}`, { method: "PATCH", body: changes }));
  const reply = async (e) => {
    e.preventDefault();
    setSending(true);
    await run(async () => { await api(`/tickets/${id}/comments`, { method: "POST", body: { body, internal } }); setBody(""); setInternal(false); });
    setSending(false);
  };
  const attach = (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const bad = checkFile(file);
    if (bad) { setMsg(bad); e.target.value = ""; return; }
    const form = new FormData();
    form.append("file", file);
    run(() => api(`/tickets/${id}/attachments`, { method: "POST", form }));
    e.target.value = "";
  };

  if (loading && !t) return <Loading />;
  if (error && !t) return <div className="panel form-panel"><ErrorMsg error={error} /><Link to="/tickets">Back to tickets</Link></div>;
  const closed = t.status === "closed";
  return (
    <>
      <p className="crumbs"><Link to={staff ? "/staff/queue" : "/tickets"}>{staff ? "Ticket queue" : "My tickets"}</Link> / #{t.id}</p>
      <ErrorMsg error={notice} />
      <div className="ticket-grid">
        <div>
          <div className="ticket-title"><h1>{t.subject}</h1><span className="num">#{t.id}</span></div>
          <p className="muted small">Opened by {t.customer.name} on {fmt(t.created_at)}</p>
          <div className="description"><p className="rich" style={{ margin: 0 }}>{t.description}</p></div>

          <div className="thread" aria-label="Conversation">
            {t.comments.map((c) => (
              <div key={c.id} className={`msg ${c.internal ? "internal" : ""}`}>
                <Avatar name={c.author.name} staff={c.author.role !== "customer"} />
                <div>
                  <div className="msg-head">
                    <strong>{c.author.name}</strong>
                    {c.author.role !== "customer" && <span className={`tag role-${c.author.role}`}>{c.author.role}</span>}
                    {c.internal && <span className="tag internal">Internal note</span>}
                    <span className="muted small">{fmt(c.created_at)}</span>
                  </div>
                  <div className="msg-body"><p className="rich">{c.body}</p></div>
                </div>
              </div>
            ))}
            {t.comments.length === 0 && <p className="muted" style={{ marginTop: 18 }}>No replies yet.</p>}
          </div>

          <ErrorMsg error={msg} />
          {closed && !staff ? <p className="muted">This ticket is closed.</p> : (
            <form onSubmit={reply} className="composer">
              <label htmlFor="reply" className="sr">Your reply</label>
              <textarea id="reply" rows={4} placeholder="Write a reply…" value={body} onChange={(e) => setBody(e.target.value)} required maxLength={5000} />
              <div className="composer-foot">
                {staff
                  ? <label className="inline"><input type="checkbox" checked={internal} onChange={(e) => setInternal(e.target.checked)} /> Internal note (customer cannot see it)</label>
                  : <span />}
                <div className="row">
                  {!staff && <button type="button" className="btn ghost" onClick={() => patch({ status: "closed" })}>Close ticket</button>}
                  <button className="btn" disabled={sending}>{sending ? "Sending…" : "Send reply"}</button>
                </div>
              </div>
            </form>
          )}
        </div>

        <aside className="props" aria-label="Ticket details">
          <h2>Status</h2>
          {staff ? (
            <label><span>Status</span>
              <select value={t.status} onChange={(e) => patch({ status: e.target.value })}>
                <option value="open">Open</option><option value="in_progress">In progress</option>
                <option value="resolved">Resolved</option><option value="closed">Closed</option>
              </select>
            </label>
          ) : <dl><dd><StatusBadge status={t.status} /></dd></dl>}
          <h2>Priority</h2>
          {staff ? (
            <label><span>Priority</span>
              <select value={t.priority} onChange={(e) => patch({ priority: e.target.value })}>
                <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option>
              </select>
            </label>
          ) : <dl><dd><PriorityBadge priority={t.priority} /></dd></dl>}
          <h2>Assigned to</h2>
          {staff ? (
            <label><span>Assignee</span>
              <select value={t.assignee?.id || ""} onChange={(e) => (e.target.value ? patch({ assignee_id: Number(e.target.value) }) : patch({ unassign: true }))}>
                <option value="">Unassigned</option>
                {(agents.data || []).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
              </select>
            </label>
          ) : <dl><dd>{t.assignee?.name || "Not assigned yet"}</dd></dl>}
          <h2>Requester</h2>
          <dl><dd>{t.customer.name}<br /><span className="muted small">{t.customer.email}</span></dd></dl>
          <h2>Attachments</h2>
          {t.attachments.length === 0 && <p className="muted small">No files attached.</p>}
          <ul className="files">
            {t.attachments.map((a) => (
              <li key={a.id}>
                <button className="link" onClick={() => run(() => download(a.id, a.filename))}>{a.filename}</button>
                <span className="muted small num">{Math.max(1, Math.round(a.size / 1024))} KB</span>
              </li>
            ))}
          </ul>
          {!closed && (
            <label className="inline">
              <input type="file" accept={ACCEPT} onChange={attach} aria-label="Add a file" />
            </label>
          )}
        </aside>
      </div>
    </>
  );
}
