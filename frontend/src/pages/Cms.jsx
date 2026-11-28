import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { ErrorMsg, fmt, Loading, Rich, useLoad } from "../components";

export function CmsList() {
  const { data, error, loading, reload } = useLoad(() => api("/cms/articles"));
  const [msg, setMsg] = useState("");
  async function remove(a) {
    if (!confirm(`Delete "${a.title}"?`)) return;
    try { await api(`/cms/articles/${a.id}`, { method: "DELETE" }); reload(); } catch (e) { setMsg(e.message); }
  }
  return (
    <>
      <div className="page-head">
        <div><h1>Manage content</h1><p>FAQs and guides. Customers only see published entries.</p></div>
        <Link className="btn" to="/cms/new">New entry</Link>
      </div>
      <ErrorMsg error={error || msg} />
      {loading ? <Loading /> : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Title</th><th>Type</th><th>Category</th><th>State</th><th>Updated</th><th /></tr></thead>
            <tbody>
              {data.map((a) => (
                <tr key={a.id}>
                  <td><Link to={`/cms/${a.id}`}>{a.title}</Link></td>
                  <td style={{ textTransform: "uppercase", fontSize: ".78rem" }}>{a.kind}</td>
                  <td>{a.category}</td>
                  <td><span className={`status ${a.published ? "published" : "draft"}`}>{a.published ? "Published" : "Draft"}</span></td>
                  <td className="muted">{fmt(a.updated_at)}</td>
                  <td><button className="btn small ghost danger" onClick={() => remove(a)}>Delete</button></td>
                </tr>
              ))}
            </tbody>
          </table>
          {!data.length && <p className="empty">No content yet.</p>}
        </div>
      )}
    </>
  );
}

export function CmsEditor() {
  const { id } = useParams();
  const nav = useNavigate();
  const [f, setF] = useState({ kind: "faq", title: "", category: "General", body: "", published: false });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(!!id);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (!id) return;
    api("/cms/articles").then((all) => {
      const a = all.find((x) => String(x.id) === id);
      if (a) setF({ kind: a.kind, title: a.title, category: a.category, body: a.body, published: a.published });
      else setError("Entry not found");
    }).catch((e) => setError(e.message)).finally(() => setLoading(false));
  }, [id]);

  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  async function save(e) {
    e.preventDefault();
    setError(""); setSaved(false);
    try {
      if (id) { await api(`/cms/articles/${id}`, { method: "PUT", body: f }); setSaved(true); }
      else { await api("/cms/articles", { method: "POST", body: f }); nav("/cms"); }
    } catch (err) { setError(err.message); }
  }

  if (loading) return <Loading />;
  return (
    <>
      <p className="crumbs"><Link to="/cms">Manage content</Link> / {id ? "Edit" : "New"}</p>
      <div className="editor">
        <form className="panel" onSubmit={save}>
          <h1>{id ? "Edit entry" : "New entry"}</h1>
          <label>Type
            <select value={f.kind} onChange={set("kind")}><option value="faq">FAQ</option><option value="article">Knowledge-base article</option></select>
          </label>
          <label>{f.kind === "faq" ? "Question" : "Title"}<input value={f.title} onChange={set("title")} required minLength={3} maxLength={200} /></label>
          <label>Category<input value={f.category} onChange={set("category")} required maxLength={80} /></label>
          <label>{f.kind === "faq" ? "Answer" : "Content"}<textarea rows={10} value={f.body} onChange={set("body")} required /></label>
          <p className="hint">A blank line starts a new paragraph. Wrap text in **double asterisks** for bold.</p>
          <label className="inline"><input type="checkbox" checked={f.published} onChange={set("published")} /> Published</label>
          <ErrorMsg error={error} />
          {saved && <p className="notice" role="status">Saved.</p>}
          <div className="row" style={{ marginTop: 18 }}><button className="btn">Save</button><Link className="btn ghost" to="/cms">Back</Link></div>
        </form>
        <aside className="panel">
          <p className="cat-title" style={{ marginTop: 0 }}>Preview</p>
          <h2 style={{ fontSize: "1.3rem", marginBottom: 10 }}>{f.title || "Untitled"}</h2>
          <Rich text={f.body || "Nothing written yet."} />
        </aside>
      </div>
    </>
  );
}
