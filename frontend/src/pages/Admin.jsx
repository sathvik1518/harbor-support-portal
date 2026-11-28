import { useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { ErrorMsg, Loading, useLoad } from "../components";

export function UsersPage() {
  const { user: me } = useAuth();
  const { data, error, loading, reload } = useLoad(() => api("/users"));
  const [msg, setMsg] = useState("");
  async function setRole(u, role) {
    setMsg("");
    try { await api(`/users/${u.id}/role`, { method: "PATCH", body: { role } }); reload(); } catch (e) { setMsg(e.message); }
  }
  return (
    <>
      <div className="page-head"><div><h1>Users</h1><p>Change who can answer tickets and edit content. You cannot change your own role.</p></div></div>
      <ErrorMsg error={error || msg} />
      {loading && !data ? <Loading /> : data && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Name</th><th>Email</th><th style={{ width: 180 }}>Role</th></tr></thead>
            <tbody>
              {data.map((u) => (
                <tr key={u.id}>
                  <td>{u.name}</td><td className="muted">{u.email}</td>
                  <td>
                    <select aria-label={`Role of ${u.name}`} value={u.role} disabled={u.id === me.id} onChange={(e) => setRole(u, e.target.value)}>
                      <option value="customer">Customer</option><option value="agent">Agent</option><option value="admin">Admin</option>
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
