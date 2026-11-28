import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { useAuth, isStaff } from "../auth";
import { ErrorMsg, Loading, Rich, useLoad } from "../components";

export function Home() {
  const [q, setQ] = useState("");
  const nav = useNavigate();
  const { user } = useAuth();
  const faqs = useLoad(() => api("/articles?kind=faq"));
  const articles = useLoad(() => api("/articles?kind=article"));
  return (
    <>
      <section className="hero">
        <h1>How can we help?</h1>
        <p>Search our guides, or open a ticket and a support agent will reply here.</p>
        <form className="searchbar" onSubmit={(e) => { e.preventDefault(); nav(`/kb?q=${encodeURIComponent(q)}`); }} role="search">
          <input aria-label="Search the knowledge base" placeholder="Search for a topic, e.g. password" value={q} onChange={(e) => setQ(e.target.value)} />
          <button className="btn">Search</button>
        </form>
      </section>

      <div className="split">
        <section>
          <div className="section-title"><h2>Common questions</h2><Link to="/faq">All FAQs</Link></div>
          <ErrorMsg error={faqs.error} />
          {faqs.loading ? <Loading /> : <Faqs items={faqs.data.slice(0, 5)} />}

          <div className="section-title" style={{ marginTop: 32 }}><h2>Guides</h2><Link to="/kb">Browse all</Link></div>
          {articles.loading ? <Loading /> : (
            <ul className="kb-list">
              {articles.data.slice(0, 4).map((a) => (
                <li key={a.id}><Link to={`/kb/${a.slug}`}>{a.title}</Link><span className="tag">{a.category}</span></li>
              ))}
            </ul>
          )}
        </section>
        <aside className="aside-note">
          <h3>Still stuck?</h3>
          <p className="muted">Send us the details and any screenshots. We usually reply within one working day.</p>
          <Link className="btn" to={user ? (isStaff(user) ? "/staff/queue" : "/tickets/new") : "/login"}>
            {isStaff(user) ? "Open the ticket queue" : "Contact support"}
          </Link>
        </aside>
      </div>
    </>
  );
}

function Faqs({ items }) {
  if (!items.length) return <p className="muted">Nothing here yet.</p>;
  return items.map((a) => (
    <details key={a.id} className="faq">
      <summary>{a.title}</summary>
      <Rich text={a.body} />
    </details>
  ));
}

export function FaqPage() {
  const [q, setQ] = useState("");
  const { data, error, loading } = useLoad(() => api(`/articles?kind=faq&q=${encodeURIComponent(q)}`), [q]);
  const groups = (data || []).reduce((m, a) => ((m[a.category] ||= []).push(a), m), {});
  return (
    <>
      <div className="page-head"><div><h1>Frequently asked questions</h1><p>Quick answers to the questions we hear most.</p></div></div>
      <input aria-label="Filter FAQs" placeholder="Filter questions…" style={{ maxWidth: 360 }} value={q} onChange={(e) => setQ(e.target.value)} />
      <ErrorMsg error={error} />
      {loading && <Loading />}
      {Object.entries(groups).map(([cat, items]) => (
        <section key={cat}><h2 className="cat-title">{cat}</h2><Faqs items={items} /></section>
      ))}
      {!loading && !error && !data.length && <p className="muted" style={{ marginTop: 20 }}>No questions match your filter.</p>}
    </>
  );
}

export function KbList() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") || "";
  const { data, error, loading } = useLoad(() => api(`/articles?kind=article&q=${encodeURIComponent(q)}`), [q]);
  return (
    <>
      <div className="page-head"><div><h1>Knowledge base</h1><p>Guides and how-tos written by our support team.</p></div></div>
      <input aria-label="Search articles" placeholder="Search articles…" style={{ maxWidth: 360 }} value={q} onChange={(e) => setParams(e.target.value ? { q: e.target.value } : {})} />
      <ErrorMsg error={error} />
      {loading && <Loading />}
      {data && data.length > 0 && (
        <ul className="kb-list">
          {data.map((a) => (
            <li key={a.id}><Link to={`/kb/${a.slug}`}>{a.title}</Link><span className="tag">{a.category}</span></li>
          ))}
        </ul>
      )}
      {!loading && !error && !data.length && <p className="muted" style={{ marginTop: 20 }}>No articles found.</p>}
    </>
  );
}

export function ArticlePage() {
  const { slug } = useParams();
  const { data, error, loading } = useLoad(() => api(`/articles/${slug}`), [slug]);
  if (loading) return <Loading />;
  if (error) return <div className="panel form-panel"><ErrorMsg error={error} /><Link to="/kb">Back to the knowledge base</Link></div>;
  return (
    <article className="article">
      <p className="crumbs"><Link to="/kb">Knowledge base</Link> / {data.category}</p>
      <h1>{data.title}</h1>
      <Rich text={data.body} />
    </article>
  );
}
