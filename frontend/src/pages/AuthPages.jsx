import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { isStaff, useAuth } from "../auth";
import { ErrorMsg } from "../components";

const DEMO = [
  ["Customer", "customer@example.com"], ["Customer 2", "customer2@example.com"], ["Customer 3", "customer3@example.com"],
  ["Agent", "agent@example.com"], ["Agent 2", "agent2@example.com"], ["Admin", "admin@example.com"],
];

function AuthForm({ mode }) {
  const { login, register } = useAuth();
  const nav = useNavigate();
  const from = useLocation().state?.from;
  const [f, setF] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const isLogin = mode === "login";

  async function submit(e) {
    e.preventDefault();
    await go(() => (isLogin ? login(f.email, f.password) : register(f.name, f.email, f.password)));
  }

  async function go(action) {
    setError("");
    setBusy(true);
    try {
      const u = await action();
      nav(from || (isStaff(u) ? "/staff" : "/tickets"), { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-wrap">
      <form className="panel" onSubmit={submit}>
        <h1>{isLogin ? "Sign in" : "Create your account"}</h1>
        <p className="muted">{isLogin ? "Use the email you registered with." : "Track your tickets and replies in one place."}</p>
        {!isLogin && (
          <label>Name<input value={f.name} onChange={set("name")} required maxLength={120} autoComplete="name" /></label>
        )}
        <label>Email<input type="email" value={f.email} onChange={set("email")} required autoComplete="email" /></label>
        <label>Password
          <input type="password" value={f.password} onChange={set("password")} required minLength={isLogin ? 1 : 8}
            autoComplete={isLogin ? "current-password" : "new-password"} />
        </label>
        {!isLogin && <p className="hint">Use at least 8 characters.</p>}
        <ErrorMsg error={error} />
        <button className="btn" style={{ width: "100%", marginTop: 18 }} disabled={busy}>
          {busy ? "Please wait…" : isLogin ? "Sign in" : "Register"}
        </button>
        <hr className="divider" />
        <p className="muted small" style={{ margin: 0 }}>
          {isLogin ? <>New here? <Link to="/register">Create an account</Link></> : <>Already registered? <Link to="/login">Sign in</Link></>}
        </p>
      </form>
      {isLogin && (
        <div className="panel" style={{ marginTop: 14 }}>
          <p className="muted small" style={{ margin: "0 0 10px" }}>Demo accounts: click to sign in instantly</p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            {DEMO.map(([label, email]) => (
              <button key={email} type="button" className="btn ghost small" disabled={busy}
                onClick={() => go(() => login(email, "Passw0rd!"))}>{label}</button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export const LoginPage = () => <AuthForm mode="login" />;
export const RegisterPage = () => <AuthForm mode="register" />;
