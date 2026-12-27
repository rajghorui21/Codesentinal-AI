import { useState } from "react";

type Alert = {
  number: number;
  package: string;
  manifest: string;
  severity: string;
  patched: string | null;
};
type Summary = { alerts: Alert[]; truncated: boolean };

export default function Dependencies({ repo }: { repo: string }) {
  const [report, show] = useState<Summary | null>(null),
    [message, status] = useState(""),
    [busy, setBusy] = useState(false);
  async function load() {
    setBusy(true);
    status("Loading the repository’s open Dependabot alerts…");
    show(null);
    try {
      const response = await fetch(
        "/api/repositories/" + repo + "/dependencies",
      );
      if (!response.ok)
        throw new Error(
          "Unable to read alerts. Check GitHub access, the Dependabot alerts read permission and repository settings.",
        );
      const data: Summary = await response.json();
      show(data);
      status(
        data.alerts.length
          ? data.truncated
            ? "First 1,000 open alerts"
            : data.alerts.length + " open alerts"
          : "GitHub reports no open Dependabot alerts.",
      );
    } catch (error) {
      status(String(error));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="mt-4 border-t border-solid border-gray-100 py-3">
      <button disabled={busy} className="secondary" onClick={load}>
        {report ? "Refresh dependency alerts" : "View dependency alerts"}
      </button>
      <p role="status" className="my-2 text-slate-600">
        {message}
      </p>
      {report?.alerts.map((a) => (
        <div key={a.number} className="flex flex-wrap gap-3 py-2 items-center">
          <strong>{a.package}</strong>
          <span>{a.severity}</span>
          <span>{a.manifest}</span>
          <span>
            {a.patched
              ? "First fixed version · " + a.patched
              : "No patch listed"}
          </span>
          <a
            className="text-violet-700 underline"
            href={
              "https://github.com/" + repo + "/security/dependabot/" + a.number
            }
            target="_blank"
            rel="noreferrer"
          >
            Open on GitHub
          </a>
        </div>
      ))}
    </div>
  );
}
