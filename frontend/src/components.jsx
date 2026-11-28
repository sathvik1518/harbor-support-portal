import { useEffect, useState } from "react";

export const fmt = (iso) => new Date(iso).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
export const label = (s) => s.replace("_", " ");
const initials = (name) => name.split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();

export const StatusBadge = ({ status }) => <span className={`status ${status}`}>{label(status)}</span>;
export const PriorityBadge = ({ priority }) => <span className={`prio ${priority}`}>{priority}</span>;
export const Avatar = ({ name, staff }) => <span className={`avatar ${staff ? "staff" : ""}`} aria-hidden="true">{initials(name)}</span>;
export const ErrorMsg = ({ error }) => (error ? <p className="alert" role="alert">{error}</p> : null);
export const Loading = () => <p className="muted">Loading…</p>;

/** Safe mini-formatter: blank line = new paragraph, **text** = bold. No HTML is ever injected. */
export function Rich({ text }) {
  return text.split(/\n{2,}/).map((para, i) => (
    <p key={i} className="rich">
      {para.split("\n").map((line, j) => (
        <span key={j}>
          {j > 0 && <br />}
          {line.split(/(\*\*[^*]+\*\*)/).map((part, k) =>
            part.startsWith("**") && part.endsWith("**") ? <strong key={k}>{part.slice(2, -2)}</strong> : part
          )}
        </span>
      ))}
    </p>
  ));
}

/** Loads data from an async function; returns {data, error, loading, reload}. */
export function useLoad(fn, deps = []) {
  const [state, setState] = useState({ data: null, error: "", loading: true });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, loading: true, error: "" }));
    fn()
      .then((data) => alive && setState({ data, error: "", loading: false }))
      .catch((e) => alive && setState({ data: null, error: e.message, loading: false }));
    return () => { alive = false; };
  }, [...deps, tick]); // eslint-disable-line react-hooks/exhaustive-deps
  return { ...state, reload: () => setTick((t) => t + 1) };
}
