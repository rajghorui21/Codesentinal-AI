import Dependencies from "./Dependencies";
import { useState, useEffect } from "react";
type Job = {
  id: string;
  repository: string;
  number: number;
  status: string;
  attempts: number;
};
export async function submit(url: string, body: object) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "Request failed");
  return data;
}
export function Automation({
  repos,
  onReview,
}: {
  repos: string[];
  onReview: (repo: string, n: number | null) => void;
}) {
  const [name, choose] = useState(""),
    [counts, setCounts] = useState<Record<string, number>>({}),
    [jobs, update] = useState<Job[]>([]),
    [connected, setConnected] = useState<string[]>([]),
    [message, setMessage] = useState(""),
    [pulls, setPulls] = useState<{ number: number; title: string }[]>([]);
  useEffect(() => {
    async function load() {
      try {
        const res = await fetch("/api/jobs");
        if (res.ok) {
          const data = await res.json();
          update(data.jobs);
          setCounts(data.counts || {});
          setConnected(data.connected);
        }
      } catch {
        setMessage("Could not load jobs");
      }
    }
    load();
    const timer = setInterval(load, 10000);
    return () => clearInterval(timer);
  }, []);
  async function browse(value: string) {
    choose(value);
    setPulls([]);
    setMessage("");
    if (!value) return;
    try {
      const r = await fetch("/api/repositories/" + value + "/pulls");
      const list = await r.json();
      if (!r.ok) throw new Error(list.detail);
      setPulls(list);
      if (!list.length) setMessage("No open pull requests");
    } catch (e) {
      setMessage(String(e));
    }
  }
  return (
    <section className="panel p-6 mb-5">
      <h2>Pull request automation</h2>
      <div className="flex items-center gap-3 flex-wrap my-4">
        <select
          aria-label="Select repository"
          value={name}
          onChange={(e) => browse(e.target.value)}
        >
          <option value="">Choose repository</option>
          {repos.map((r) => (
            <option key={r}>{r}</option>
          ))}
        </select>
        {name &&
          (connected.includes(name) ? (
            <>
              <span>Connected</span>
              <button
                className="secondary"
                onClick={async () => {
                  try {
                    const result = await submit(
                      "/api/repositories/" + name + "/sync",
                      {},
                    );
                    setMessage(
                      result.queued
                        ? "Queued " + result.queued + " new reviews."
                        : "No new, non-draft pull requests to review.",
                    );
                  } catch (e) {
                    setMessage(String(e));
                  }
                }}
              >
                Check open PRs
              </button>
              <button className="primary" onClick={() => onReview(name, null)}>
                Review default branch
              </button>
            </>
          ) : (
            <button
              className="primary"
              onClick={async () => {
                try {
                  await submit("/api/repositories/connect", { name });
                  setConnected([...connected, name]);
                  setMessage(
                    "Connected. Choose a review below or check for open pull requests.",
                  );
                } catch (e) {
                  setMessage(String(e));
                }
              }}
            >
              Connect repository
            </button>
          ))}
      </div>
      <p role="status">{message}</p>
      {name && connected.includes(name) && (
        <Dependencies key={name} repo={name} />
      )}
      {pulls.map((p) => (
        <button
          className="block py-2 text-violet-700"
          key={p.number}
          onClick={() => onReview(name, p.number)}
        >
          Review #{p.number} · {p.title}
        </button>
      ))}
      {!!jobs.length && (
        <div className="mt-4 border-t border-gray-100 pt-3">
          <h3>Worker history</h3>
          <p className="my-2 text-slate-600">
            {Object.entries(counts)
              .map(([state, n]) => n + " " + state)
              .join(" · ")}
          </p>
        </div>
      )}
      {jobs.map((j) => (
        <p className="my-3" key={j.id}>
          {j.repository} #{j.number} · {j.status}
          {j.attempts > 1 ? " · Attempt " + j.attempts + " of 4" : ""}
        </p>
      ))}
    </section>
  );
}
