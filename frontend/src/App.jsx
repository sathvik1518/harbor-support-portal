import { Link, NavLink, Route, Routes, useNavigate } from "react-router-dom";
import { isStaff, Protected, useAuth } from "./auth";
import { Home, FaqPage, KbList, ArticlePage } from "./pages/Public";
import { LoginPage, RegisterPage } from "./pages/AuthPages";
import { MyTickets, NewTicket, TicketDetail } from "./pages/Tickets";
import { Dashboard, Queue } from "./pages/Staff";
import { CmsList, CmsEditor } from "./pages/Cms";
import { UsersPage } from "./pages/Admin";

function Header() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  return (
    <header className="topbar">
      <Link to="/" className="brand"><span className="brand-mark" aria-hidden="true" />Harbor Help Center</Link>
      <nav className="topnav" aria-label="Main">
        <NavLink to="/kb">Knowledge base</NavLink>
        <NavLink to="/faq">FAQ</NavLink>
        {user && !isStaff(user) && <NavLink to="/tickets">My tickets</NavLink>}
      </nav>
      <div className="account">
        {user ? (
          <>
            <span className="name">{user.name}<small>{user.role}</small></span>
            <button className="btn small ghost" onClick={() => { logout(); nav("/"); }}>Sign out</button>
          </>
        ) : (
          <>
            <Link className="btn small ghost" to="/login">Sign in</Link>
            <Link className="btn small" to="/register">Create account</Link>
          </>
        )}
      </div>
    </header>
  );
}

function Sidebar({ user }) {
  return (
    <aside className="sidebar" aria-label="Staff">
      <div className="group">Support</div>
      <NavLink to="/staff" end>Dashboard</NavLink>
      <NavLink to="/staff/queue">Ticket queue</NavLink>
      <div className="group">Content</div>
      <NavLink to="/cms">Manage content</NavLink>
      {user.role === "admin" && (
        <>
          <div className="group">Administration</div>
          <NavLink to="/admin/users">Users</NavLink>
        </>
      )}
    </aside>
  );
}

const Forbidden = () => (
  <div className="panel form-panel"><h1>No access</h1><p className="muted">Your role cannot open this page.</p><Link to="/">Back to the help center</Link></div>
);
const NotFound = () => (
  <div className="panel form-panel"><h1>Page not found</h1><p className="muted">That address does not exist.</p><Link to="/">Back to the help center</Link></div>
);

const staffOnly = ["agent", "admin"];

export default function App() {
  const { user } = useAuth();
  const staff = isStaff(user);
  return (
    <>
      <Header />
      <div className={staff ? "shell" : undefined}>
        {staff && <Sidebar user={user} />}
        <main>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/faq" element={<FaqPage />} />
            <Route path="/kb" element={<KbList />} />
            <Route path="/kb/:slug" element={<ArticlePage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/tickets" element={<Protected><MyTickets /></Protected>} />
            <Route path="/tickets/new" element={<Protected><NewTicket /></Protected>} />
            <Route path="/tickets/:id" element={<Protected><TicketDetail /></Protected>} />
            <Route path="/staff" element={<Protected roles={staffOnly}><Dashboard /></Protected>} />
            <Route path="/staff/queue" element={<Protected roles={staffOnly}><Queue /></Protected>} />
            <Route path="/cms" element={<Protected roles={staffOnly}><CmsList /></Protected>} />
            <Route path="/cms/new" element={<Protected roles={staffOnly}><CmsEditor /></Protected>} />
            <Route path="/cms/:id" element={<Protected roles={staffOnly}><CmsEditor /></Protected>} />
            <Route path="/admin/users" element={<Protected roles={["admin"]}><UsersPage /></Protected>} />
            <Route path="/forbidden" element={<Forbidden />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </main>
      </div>
    </>
  );
}
