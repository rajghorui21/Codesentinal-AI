import { Automation, submit } from "./Automation";
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowDown,
  ArrowDownToLine,
  ArrowRight,
  ArrowUpRight,
  Bell,
  BookOpen,
  Box,
  Check,
  CheckCheck,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  Code2,
  ExternalLink,
  FileCode2,
  FileText,
  GitBranch,
  Github,
  GitPullRequest,
  LayoutDashboard,
  LoaderCircle,
  LockKeyhole,
  MoreHorizontal,
  Plus,
  Search,
  Settings,
  Shield,
  ShieldCheck,
  Sparkles,
  Terminal,
  TriangleAlert,
  X,
  Zap,
} from "lucide-react";
import "./styles.css";

type Issue = {
  title: string;
  severity: string;
  category: string;
  file: string;
  line: number;
  suggestion: string;
  source?: string;
  accepted?: boolean;
};
type Review = {
  sha?: string;
  skipped?: string[];
  incomplete?: string[];
  latency_ms?: number;
  usage?: { model?: string; total_tokens?: number; estimated_usd?: number };
  id: string;
  title: string;
  repository: string;
  number: number | null;
  created_at: string;
  status: string;
  issues: Issue[];
  engines: string[];
  files: number;
  demo: boolean;
};
const sampleIssue: Issue = {
  title: "Potential SQL injection in user query",
  severity: "High",
  category: "Security",
  file: "app/services/users.py",
  line: 42,
  suggestion:
    "Use a parameterized query. Pass user input as a bound parameter instead of interpolating it into the SQL statement.",
  source: "Bandit",
};
const demoReviews: Review[] = [
  {
    id: "d1",
    title: "feat: add user authentication flow",
    repository: "acme / backend-api",
    number: 128,
    created_at: "2026-12-26T09:15:00Z",
    status: "Action needed",
    issues: [
      sampleIssue,
      {
        ...sampleIssue,
        title: "Mutable default argument",
        severity: "Medium",
        category: "Bug",
        file: "app/auth.py",
        line: 18,
        suggestion:
          "Use None as the default and create a fresh dictionary inside the function.",
      },
      {
        ...sampleIssue,
        title: "Unused import: os",
        severity: "Low",
        category: "Quality",
        line: 3,
        suggestion: "Remove the unused import.",
      },
    ],
    engines: ["Ruff", "Bandit", "AI"],
    files: 8,
    demo: true,
  },
  {
    id: "d2",
    title: "fix: handle empty response in payment service",
    repository: "acme / payment-service",
    number: 86,
    created_at: "2026-12-25T10:00:00Z",
    status: "Approved",
    issues: [],
    engines: ["Ruff", "Bandit", "AI"],
    files: 3,
    demo: true,
  },
  {
    id: "d3",
    title: "refactor: optimize database queries",
    repository: "acme / backend-api",
    number: 126,
    created_at: "2026-12-24T10:00:00Z",
    status: "Reviewed",
    issues: [
      {
        ...sampleIssue,
        title: "Query inside a loop",
        severity: "Medium",
        category: "Quality",
        suggestion: "Batch the lookup to reduce repeated database round trips.",
      },
      {
        ...sampleIssue,
        title: "Bare except hides failures",
        severity: "Low",
        category: "Quality",
        line: 61,
        suggestion: "Catch the specific database exception.",
      },
    ],
    engines: ["Ruff", "Bandit", "AI"],
    files: 5,
    demo: true,
  },
  {
    id: "d4",
    title: "feat: add rate limiting middleware",
    repository: "acme / gateway",
    number: 54,
    created_at: "2026-12-23T10:00:00Z",
    status: "Approved",
    issues: [],
    engines: ["Ruff", "Bandit", "AI"],
    files: 4,
    demo: true,
  },
  {
    id: "d5",
    title: "chore: update dependencies",
    repository: "acme / data-pipeline",
    number: 42,
    created_at: "2026-12-22T10:00:00Z",
    status: "Action needed",
    issues: [
      {
        ...sampleIssue,
        title: "Unsafe deserialization",
        severity: "Critical",
        file: "pipeline/loader.py",
        suggestion: "Use a safe structured format for untrusted input.",
      },
    ],
    engines: ["Bandit", "AI"],
    files: 2,
    demo: true,
  },
];
const nav = [
  { label: "Overview", icon: LayoutDashboard },
  { label: "Repositories", icon: Box },
  { label: "Reviews", icon: GitPullRequest },
  { label: "Security", icon: ShieldCheck },
  { label: "Suggestions", icon: Sparkles },
  { label: "Reports", icon: FileText },
];
function download(name: string, content: string) {
  const url = URL.createObjectURL(
    new Blob([content], { type: "text/markdown" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}
function App() {
  const [page, setPage] = useState("Overview"),
    [query, setQuery] = useState(""),
    [period, setPeriod] = useState("Last 7 days"),
    [filter, setFilter] = useState("All statuses"),
    [modal, setModal] = useState(false),
    [selected, setSelected] = useState<Review | null>(null),
    [demo, setDemo] = useState(true),
    [reviews, setReviews] = useState<Review[]>([]),
    [health, setHealth] = useState<{
      login_required: boolean;
      oauth: boolean;
      github_configured: boolean;
      ai_configured: boolean;
      provider: string;
      model: string;
      webhooks: boolean;
      polling: boolean;
      auto_publish: boolean;
      auto_ai: boolean;
      app_mode: boolean;
      database: string;
    } | null>(null),
    [toast, setToast] = useState(""),
    [notifications, setNotifications] = useState(false),
    [repoFilter, setRepoFilter] = useState("All repositories");
  const [suffix, setSuffix] = useState("py"),
    [historyLimit, setHistoryLimit] = useState(50),
    [title, setTitle] = useState("Review code"),
    [code, setCode] = useState(
      "def calculate_average(numbers):\n    return sum(numbers) / len(numbers)\n",
    ),
    [repo, setRepo] = useState(""),
    [pr, setPr] = useState(""),
    [mode, setMode] = useState("code"),
    [ai, setAi] = useState(false),
    [consent, setConsent] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [connected, setConnected] = useState<
      { name: string; language: string; private: boolean; url: string }[]
    >([]);
  useEffect(() => {
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then(setHealth)
      .catch(() => setHealth(null));
    fetch("/api/reviews")
      .then((r) => (r.ok ? r.json() : []))
      .then((data) => {
        setReviews(data);
        if (data.length) setDemo(false);
      })
      .catch(() => {});
    fetch("/api/repositories")
      .then(async (r) => {
        if (!r.ok) {
          if (r.status === 401) return [];
          throw new Error((await r.json()).detail);
        }
        return r.json();
      })
      .then((list) => {
        setConnected(list);
        if (list.length) setDemo(false);
      })
      .catch((err) => setToast(String(err)));
  }, []);
  useEffect(() => {
    if (toast) {
      const t = setTimeout(() => setToast(""), 4500);
      return () => clearTimeout(t);
    }
  }, [toast]);
  const [severity, setSeverity] = useState("All severities");
  useEffect(() => {
    setRepoFilter("All repositories");
    setFilter("All statuses");
    setSeverity("All severities");
  }, [demo]);
  useEffect(() => {
    if (demo || !health || health.login_required) return;
    let active = true;
    const refresh = async () => {
      try {
        const data: Review[] = [];
        for (let offset = 0; offset < historyLimit; offset += 100) {
          const limit = Math.min(100, historyLimit - offset);
          const r = await fetch(
            "/api/reviews?limit=" + limit + "&offset=" + offset,
          );
          if (!r.ok) return;
          const batch: Review[] = await r.json();
          data.push(...batch);
          if (!active || batch.length < limit) break;
        }
        if (active)
          setReviews([...new Map(data.map((r) => [r.id, r])).values()]);
      } catch {
        if (active) setToast("Could not refresh review history.");
      }
    };
    if (historyLimit > 50) void refresh();
    const t = setInterval(refresh, 15000);
    return () => {
      active = false;
      clearInterval(t);
    };
  }, [demo, health, historyLimit]);
  if (health?.login_required)
    return (
      <div className="grid place-items-center min-h-screen">
        <section className="panel p-10">
          <h1>CodeSentinel AI</h1>
          <a className="primary inline-block mt-6" href="/auth/github">
            Sign in with GitHub
          </a>
        </section>
      </div>
    );
  const data = demo ? demoReviews : reviews;
  const visible = data.filter(
    (r) =>
      (r.title + " " + r.repository + " " + r.number)
        .toLowerCase()
        .includes(query.toLowerCase()) &&
      (filter === "All statuses" || r.status === filter) &&
      (repoFilter === "All repositories" || r.repository === repoFilter) &&
      (demo ||
        period === "All time" ||
        Date.now() - new Date(r.created_at).getTime() <
          Number(period === "Last 7 days" ? 7 : 30) * 86400000),
  );
  const issues = visible.flatMap((r) =>
    r.issues.map((i) => ({ ...i, review: r })),
  );
  const findings = issues.filter(
    (i) =>
      (page !== "Security" || i.category === "Security") &&
      (severity === "All severities" || i.severity === severity),
  );
  const rated = issues.filter((i) => i.accepted !== undefined);
  function notes(r: Review) {
    return [
      r.sha && "Commit " + r.sha,
      "Checks · " + r.engines.join(", "),
      ...(r.incomplete || []),
      ...(r.skipped || []).map((name) => "Skipped " + name),
    ]
      .filter(Boolean)
      .join("\n");
  }
  const report = () =>
    download(
      "codesentinel-report.md",
      `# CodeSentinel AI review report\n\n${demo ? "Sample data — demonstration only" : "Local review history"}\n\n` +
        visible
          .map(
            (r) =>
              `## ${r.title}\n${r.repository} · ${r.status}\n${notes(r)}\n\n` +
              r.issues
                .map(
                  (i) =>
                    `- **${i.severity}: ${i.title}** — ${i.file}:${i.line}\n  ${i.suggestion}`,
                )
                .join("\n"),
          )
          .join("\n\n"),
    );
  async function runReview(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/reviews", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          filename: "snippet." + suffix,
          code: mode === "code" ? code : "",
          repository: mode === "code" ? "local/playground" : repo,
          pull_number: mode === "github" ? Number(pr) : null,
          repository_review: mode === "repository",
          use_ai: ai,
          consent,
        }),
      });
      const result = await response.json();
      if (!response.ok)
        throw new Error(
          typeof result.detail === "string"
            ? result.detail
            : "Please check the review fields.",
        );
      setReviews([result, ...reviews]);
      setDemo(false);
      setModal(false);
      setSelected(result);
      setToast("Review complete. Your results are ready.");
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Could not reach the API. Start the backend and try again.",
      );
    } finally {
      setBusy(false);
    }
  }
  function openNew() {
    setAi(false);
    setConsent(false);
    setError("");
    setModal(true);
  }
  return (
    <div className="app">
      <aside className="sidebar">
        <a className="brand" href="#" onClick={() => setPage("Overview")}>
          <span className="brand-mark">
            <Shield size={24} />
            <span>✦</span>
          </span>
          <span>
            CodeSentinel<span className="ai-tag">AI</span>
          </span>
        </a>
        <button
          className="workspace"
          onClick={() => {
            setDemo(!demo);
            setToast(
              demo
                ? "Showing your local workspace"
                : "Showing the demo workspace",
            );
          }}
        >
          <span className="workspace-avatar">{demo ? "A" : "L"}</span>
          <span>
            <strong>{demo ? "Acme workspace" : "Local workspace"}</strong>
            <small>
              {demo ? "Demo organization" : "Your review workspace"}
            </small>
          </span>
          <ChevronDown size={15} />
        </button>
        <div className="nav-label">WORKSPACE</div>
        <nav>
          {nav.map((n) => (
            <button
              key={n.label}
              aria-label={n.label}
              title={n.label}
              className={page === n.label ? "active" : ""}
              onClick={() => {
                setPage(n.label);
                setQuery("");
              }}
            >
              <n.icon size={19} />
              <span>{n.label}</span>
              {n.label === "Reviews" && <em>{data.length}</em>}
              {n.label === "Security" && (
                <em className="warning-count">
                  {issues.filter((i) => i.category === "Security").length}
                </em>
              )}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="engine-card">
            <span className="engine-icon">
              <Sparkles size={18} />
            </span>
            <strong>
              A second pair of eyes.
              <br />
              For every line of code.
            </strong>
            <p>
              Catch issues early. Ship with
              <br />a little more confidence.
            </p>
            <button onClick={openNew}>
              Try a code review <ArrowUpRight size={15} />
            </button>
          </div>
          <button className="bottom-link" onClick={() => setPage("Settings")}>
            <Settings size={18} />
            Settings
          </button>
          <button
            className="bottom-link"
            onClick={() => setPage("Documentation")}
          >
            <CircleHelp size={18} />
            Help & documentation
            <ExternalLink size={13} />
          </button>
          <div className="profile">
            <span className="user-avatar">{demo ? "JD" : "L"}</span>
            <span>
              <strong>{demo ? "Jamie Davis" : "Workspace owner"}</strong>
              <small>Local developer</small>
            </span>
            <button
              aria-label="Workspace settings"
              onClick={() => setPage("Settings")}
            >
              <MoreHorizontal size={18} />
            </button>
          </div>
        </div>
      </aside>
      <main>
        <header className="topbar">
          <div>
            <span className="breadcrumb">Workspace</span>
            <ChevronRight size={14} />
            <span>{page}</span>
          </div>
          <div className="top-actions">
            <span className="system">
              <i />
              {health ? "System operational" : "Preview mode"}
            </span>
            <span className="top-divider" />
            <button
              aria-label="Notifications"
              onClick={() => setNotifications(!notifications)}
              className="notification"
            >
              <Bell size={19} />
              <i />
            </button>
            <span className="user-avatar small">{demo ? "JD" : "L"}</span>
          </div>
          {notifications && (
            <div className="notification-panel">
              <strong>You're all caught up</strong>
              <p>
                {demo
                  ? "You’re exploring sample review activity."
                  : "New reviews will appear in your workspace."}
              </p>
            </div>
          )}
        </header>
        <div className="content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">
                YOUR CODE. A LITTLE MORE CONFIDENCE.
              </div>
              <h1>{page === "Overview" ? "Workspace overview" : page}</h1>
              <p>
                {page === "Overview"
                  ? "A clearer picture of your code health, all in one place."
                  : page === "Repositories"
                    ? "Your connected codebases, protected at every pull request."
                    : page === "Security"
                      ? "Find vulnerabilities before they find their way to production."
                      : page === "Suggestions"
                        ? "Actionable improvements for more reliable, maintainable code."
                        : page === "Reports"
                          ? "Turn review insights into a shareable record."
                          : page === "Reviews"
                            ? "Every change, reviewed with context."
                            : "Make CodeSentinel work for your team."}
              </p>
            </div>
            <button className="primary" onClick={openNew}>
              <Plus size={17} />
              New review
            </button>
          </div>
          {[
            "Overview",
            "Reviews",
            "Repositories",
            "Security",
            "Suggestions",
            "Reports",
          ].includes(page) && (
            <div className="toolbar">
              <div>
                <span className="live-dot" />
                <span>{demo ? "Demo workspace" : "Local workspace"}</span>
                <span className="toolbar-divider" />
                <button onClick={() => setDemo(!demo)}>
                  {demo ? "Sample data" : "Live review history"}
                  <ChevronDown size={13} />
                </button>
              </div>
              <div>
                <select
                  aria-label="Repository filter"
                  value={repoFilter}
                  onChange={(e) => setRepoFilter(e.target.value)}
                >
                  <option>All repositories</option>
                  {[...new Set(data.map((r) => r.repository))].map((r) => (
                    <option key={r}>{r}</option>
                  ))}
                </select>
                <select
                  aria-label="Date range"
                  value={period}
                  onChange={(e) => setPeriod(e.target.value)}
                >
                  <option>Last 7 days</option>
                  <option>Last 30 days</option>
                  <option>All time</option>
                </select>
              </div>
            </div>
          )}
          {page === "Overview" && (
            <>
              <div className="stats-grid">
                {[
                  {
                    label: "Reviews completed",
                    value: demo ? "128" : String(visible.length),
                    icon: GitPullRequest,
                    change: demo ? "+18.5%" : "Review history",
                    note: demo
                      ? "vs. previous 7 days"
                      : "saved in your workspace",
                    tone: "purple",
                    spark:
                      "0,30 10,26 20,28 30,19 40,22 50,12 60,14 70,5 80,8 90,0",
                  },
                  {
                    label: "Issues detected",
                    value: demo ? "342" : String(issues.length),
                    icon: TriangleAlert,
                    change: demo ? "−12.8%" : "Detected findings",
                    note: demo ? "vs. previous 7 days" : "across your reviews",
                    tone: "orange",
                    spark:
                      "0,5 10,9 20,7 30,18 40,15 50,21 60,19 70,27 80,25 90,32",
                  },
                  {
                    label: "Security vulnerabilities",
                    value: demo
                      ? "24"
                      : String(
                          issues.filter((i) => i.category === "Security")
                            .length,
                        ),
                    icon: ShieldCheck,
                    change: demo ? "−8.2%" : "Security checks",
                    note: demo
                      ? "vs. previous 7 days"
                      : "static analysis findings",
                    tone: "rose",
                    spark:
                      "0,3 10,8 20,6 30,14 40,11 50,22 60,20 70,26 80,24 90,32",
                  },
                  {
                    label: "Code quality score",
                    value: demo
                      ? "92"
                      : visible.length
                        ? String(
                            Math.max(
                              0,
                              100 -
                                Math.round(
                                  (issues.length / visible.length) * 5,
                                ),
                            ),
                          )
                        : "—",
                    icon: Activity,
                    change: demo ? "+6 points" : "Heuristic score",
                    note: demo
                      ? "vs. previous 7 days"
                      : "based on findings per review",
                    tone: "green",
                    spark:
                      "0,32 10,28 20,29 30,20 40,23 50,12 60,15 70,6 80,8 90,0",
                  },
                ].map((s, i) => (
                  <section className="stat-card" key={s.label}>
                    <div className="stat-top">
                      <span>{s.label}</span>
                      <span className={"stat-icon " + s.tone}>
                        <s.icon size={17} />
                      </span>
                    </div>
                    <div className="stat-value">
                      {s.value}
                      {i === 3 && <small>/ 100</small>}
                      {demo && (
                        <svg
                          width="92"
                          height="37"
                          viewBox="0 0 94 38"
                          className={s.tone}
                        >
                          <polyline
                            points={s.spark}
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2"
                            strokeLinejoin="round"
                          />
                        </svg>
                      )}
                    </div>
                    <div className="stat-note">
                      <span>
                        {i === 1 || i === 2 ? (
                          <ArrowDown size={12} />
                        ) : (
                          <ArrowUpRight size={12} />
                        )}{" "}
                        {s.change}
                      </span>
                      <small>{s.note}</small>
                    </div>
                  </section>
                ))}
              </div>
              <div className="charts-grid">
                <section className="panel activity-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Review activity</h2>
                      <p>Better code, one pull request at a time.</p>
                    </div>
                    <span className="legend">
                      <i />
                      Reviews <i />
                      Issues found
                    </span>
                  </div>
                  <div className="chart">
                    <div className="y-axis">
                      {[60, 45, 30, 15, 0].map((n) => (
                        <span key={n}>{n}</span>
                      ))}
                    </div>
                    <div className="plot">
                      <div className="grid-lines">
                        {[0, 1, 2, 3, 4].map((n) => (
                          <i key={n} />
                        ))}
                      </div>
                      <div className="bars">
                        {(demo
                          ? [
                              [17, 31],
                              [25, 43],
                              [21, 35],
                              [31, 49],
                              [25, 39],
                              [37, 56],
                              [29, 44],
                            ]
                          : Array.from({ length: 7 }, (_, i) => {
                              const day = new Date();
                              day.setDate(day.getDate() - 6 + i);
                              const rs = visible.filter(
                                (r) =>
                                  new Date(r.created_at).toDateString() ===
                                  day.toDateString(),
                              );
                              return [
                                rs.length,
                                rs.flatMap((r) => r.issues).length,
                              ];
                            })
                        ).map((v, i) => (
                          <div className="bar-group" key={i}>
                            <div className="bar-pair">
                              <div
                                style={{
                                  height:
                                    Math.min((v[0] / 60) * 100, 100) + "%",
                                }}
                                title={`${v[0]} reviews`}
                              />
                              <div
                                style={{
                                  height:
                                    Math.min((v[1] / 60) * 100, 100) + "%",
                                }}
                                title={`${v[1]} issues`}
                              />
                            </div>
                            <span>
                              {demo
                                ? [
                                    "Mon",
                                    "Tue",
                                    "Wed",
                                    "Thu",
                                    "Fri",
                                    "Sat",
                                    "Sun",
                                  ][i]
                                : new Date(
                                    Date.now() - (6 - i) * 86400000,
                                  ).toLocaleDateString("en", {
                                    weekday: "short",
                                  })}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                  <div className="chart-footer">
                    <span>
                      <span className="tiny-icon">
                        <Zap size={13} />
                      </span>
                      {demo ? (
                        <>
                          <strong>24% more</strong> code reviewed this week
                        </>
                      ) : (
                        <>
                          <strong>
                            {data.length}{" "}
                            {data.length === 1 ? "review" : "reviews"}
                          </strong>{" "}
                          in your workspace
                        </>
                      )}
                    </span>
                    <span>
                      {demo ? "Illustrative activity" : "Review history"}
                      <ArrowUpRight size={14} />
                    </span>
                  </div>
                </section>
                <section className="panel severity-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Issues by severity</h2>
                      <p>Focus on what matters most.</p>
                    </div>
                    <button
                      aria-label="Open security findings"
                      onClick={() => setPage("Security")}
                    >
                      <MoreHorizontal size={19} />
                    </button>
                  </div>
                  <div className="donut-wrap">
                    <div
                      className="donut"
                      style={
                        !demo
                          ? {
                              background: issues.length
                                ? `conic-gradient(#9b76e5 0 ${(issues.filter((i) => i.severity === "Critical").length / issues.length) * 100}%,#b697ea 0 ${(issues.filter((i) => ["Critical", "High"].includes(i.severity)).length / issues.length) * 100}%,#d0baef 0 ${(issues.filter((i) => i.severity !== "Low").length / issues.length) * 100}%,#ebe3f5 0)`
                                : "#eeeaf2",
                            }
                          : {}
                      }
                    >
                      <div>
                        <strong>{demo ? "342" : issues.length}</strong>
                        <span>Total issues</span>
                      </div>
                    </div>
                  </div>
                  <div className="severity-legend">
                    {["Critical", "High", "Medium", "Low"].map((s, i) => (
                      <div key={s}>
                        <i
                          style={{
                            background: [
                              "#9b76e5",
                              "#b697ea",
                              "#d0baef",
                              "#ebe3f5",
                            ][i],
                          }}
                        />
                        <span>{s}</span>
                        <strong>
                          {demo
                            ? [12, 38, 124, 168][i]
                            : issues.filter((x) => x.severity === s).length}
                        </strong>
                        <small>
                          {demo
                            ? ["4%", "11%", "36%", "49%"][i]
                            : `${issues.length ? Math.round((issues.filter((x) => x.severity === s).length / issues.length) * 100) : 0}%`}
                        </small>
                      </div>
                    ))}
                  </div>
                </section>
              </div>
            </>
          )}
          {["Overview", "Reviews"].includes(page) && (
            <section className="panel review-panel">
              <div className="panel-heading">
                <div className="heading-inline">
                  <h2>
                    {page === "Overview" ? "Recent reviews" : "Review history"}
                  </h2>
                  <span className="count-pill">{data.length}</span>
                </div>
                {page === "Overview" && (
                  <button
                    className="text-button"
                    onClick={() => setPage("Reviews")}
                  >
                    View all reviews
                    <ArrowRight size={15} />
                  </button>
                )}
              </div>
              <div className="table-toolbar">
                <label className="search">
                  <Search size={16} />
                  <input
                    placeholder="Search reviews..."
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                  />
                  <kbd>⌘ K</kbd>
                </label>
                <select
                  aria-label="Status filter"
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                >
                  <option>All statuses</option>
                  <option>Action needed</option>
                  <option>Approved</option>
                  <option>Reviewed</option>
                  <option>Partial</option>
                  <option>Skipped</option>
                </select>
                <button className="secondary" onClick={report}>
                  <ArrowDownToLine size={15} />
                  Export
                </button>
              </div>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Review</th>
                      <th>Status</th>
                      <th>Issues</th>
                      <th>Review engine</th>
                      <th>Reviewed</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {visible.map((r, i) => (
                      <tr
                        key={r.id}
                        onClick={() => setSelected(r)}
                        tabIndex={0}
                        onKeyDown={(e) => e.key === "Enter" && setSelected(r)}
                      >
                        <td>
                          <div className="pr-title">
                            <GitPullRequest size={17} />
                            <div>
                              <strong>{r.title}</strong>
                              <span>
                                {r.repository}
                                <b>
                                  {r.number
                                    ? "#" + r.number
                                    : r.sha?.slice(0, 8) || "local"}
                                </b>
                              </span>
                            </div>
                          </div>
                        </td>
                        <td>
                          <span
                            className={
                              "status " +
                              (r.status === "Action needed"
                                ? "needs"
                                : r.status === "Approved"
                                  ? "approved"
                                  : "reviewed")
                            }
                          >
                            {r.status === "Approved" ? (
                              <Check size={12} />
                            ) : r.status === "Action needed" ? (
                              <span className="status-dot" />
                            ) : (
                              <CheckCheck size={12} />
                            )}{" "}
                            {r.status}
                          </span>
                        </td>
                        <td>
                          {r.issues.length ? (
                            <div className="issue-badges">
                              {["Critical", "High", "Medium", "Low"].map(
                                (s) => {
                                  const count = r.issues.filter(
                                    (x) => x.severity === s,
                                  ).length;
                                  return count ? (
                                    <span
                                      key={s}
                                      className={
                                        "issue-badge " + s.toLowerCase()
                                      }
                                      title={s}
                                    >
                                      {count}
                                    </span>
                                  ) : null;
                                },
                              )}
                            </div>
                          ) : (
                            <span className="no-issues">No issues</span>
                          )}
                        </td>
                        <td>
                          <span className="engine-pills">
                            {r.engines.map((e) => (
                              <span key={e}>
                                {e === "AI" && <Sparkles size={10} />} {e}
                              </span>
                            ))}
                          </span>
                        </td>
                        <td className="time">
                          {demo
                            ? [
                                "12 min ago",
                                "48 min ago",
                                "1 hour ago",
                                "2 hours ago",
                                "3 hours ago",
                              ][i]
                            : new Date(r.created_at).toLocaleDateString()}
                        </td>
                        <td>
                          <ChevronRight size={15} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!visible.length && (
                  <div className="empty">
                    <Search size={26} />
                    <h3>No reviews found</h3>
                    <p>Try another filter or start your first review.</p>
                    <button className="secondary" onClick={openNew}>
                      New review
                    </button>
                  </div>
                )}
              </div>
              <div className="table-footer">
                <span>
                  Showing {visible.length} of {data.length} loaded reviews
                  {!demo && data.length >= historyLimit && (
                    <button
                      type="button"
                      className="secondary"
                      onClick={() => setHistoryLimit(historyLimit + 50)}
                    >
                      Load older reviews
                    </button>
                  )}
                </span>
                <span>
                  <span className="live-dot" />{" "}
                  {demo
                    ? "Sample data · explore the workflow"
                    : "Synced with your local workspace"}
                </span>
              </div>
            </section>
          )}
          {page === "Repositories" && !demo && (
            <Automation
              repos={connected.map((r) => r.name)}
              onReview={(r, n) => {
                setRepo(r);
                setPr(n ? String(n) : "");
                setMode(n ? "github" : "repository");
                openNew();
              }}
            />
          )}
          {page === "Repositories" && (
            <div className="repo-grid">
              {(demo
                ? [
                    "backend-api",
                    "payment-service",
                    "gateway",
                    "data-pipeline",
                  ].map((name) => ({
                    name: "acme/" + name,
                    language: "Python",
                    private: true,
                    url: "",
                  }))
                : connected
              ).map((r) => (
                <section className="panel repo-card" key={r.name}>
                  <div>
                    <span className="repo-icon">
                      <Box size={22} />
                    </span>
                    <span className="visibility">
                      <LockKeyhole size={11} />
                      {r.private ? "Private" : "Public"}
                    </span>
                  </div>
                  <h2>{r.name}</h2>
                  <p>Source analysis and pull request reviews.</p>
                  <div className="repo-footer">
                    <span>
                      <i />
                      {r.language || "Unspecified"}
                    </span>
                    <button
                      className="text-button"
                      onClick={() => {
                        setRepo(r.name);
                        setPr("");
                        setMode("github");
                        openNew();
                      }}
                    >
                      Review PR
                      <ArrowRight size={15} />
                    </button>
                  </div>
                </section>
              ))}
              {!demo && !connected.length && (
                <section className="panel empty">
                  <Github size={32} />
                  <h3>Connect your repositories</h3>
                  <p>
                    Configure the GitHub App or a personal access token and
                    restart the app. Check the selected repositories on GitHub.
                  </p>
                  <button
                    className="secondary"
                    onClick={() => setPage("Settings")}
                  >
                    View integration settings
                  </button>
                </section>
              )}
            </div>
          )}
          {["Security", "Suggestions"].includes(page) && (
            <section className="panel findings">
              <div className="panel-heading">
                <h2>
                  {page === "Security"
                    ? "Security findings"
                    : "Improvement suggestions"}
                </h2>
                <select
                  aria-label="Severity"
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value)}
                >
                  {["All severities", "Critical", "High", "Medium", "Low"].map(
                    (s) => (
                      <option key={s}>{s}</option>
                    ),
                  )}
                </select>
                <span className="count-pill">{findings.length}</span>
              </div>
              {findings.map((issue, i) => (
                <button
                  className="finding"
                  key={i}
                  onClick={() => setSelected(issue.review)}
                >
                  <span
                    className={"finding-icon " + issue.severity.toLowerCase()}
                  >
                    {page === "Security" ? (
                      <Shield size={20} />
                    ) : (
                      <Sparkles size={20} />
                    )}
                  </span>
                  <div>
                    <strong>{issue.title}</strong>
                    <p>{issue.suggestion}</p>
                    <small>
                      {issue.file}:{issue.line} ·{" "}
                      {issue.source || "Static analysis"}
                    </small>
                  </div>
                  <span
                    className={
                      "status " +
                      (issue.severity === "High" ||
                      issue.severity === "Critical"
                        ? "needs"
                        : "reviewed")
                    }
                  >
                    {issue.severity}
                  </span>
                  <ChevronRight size={18} />
                </button>
              ))}
              {!findings.length && (
                <div className="empty">
                  <ShieldCheck size={32} />
                  <h3>No findings to display</h3>
                  <p>Run a review to check your code.</p>
                </div>
              )}
            </section>
          )}
          {page === "Reports" && (
            <section className="panel report-card">
              <span className="report-icon">
                <FileText size={34} />
              </span>
              <div>
                <h2>Your code health, ready to share.</h2>
                <p>
                  Export your current reviews, severity levels, and improvement
                  suggestions as a Markdown report.
                </p>
                <small>
                  {visible.length} {visible.length === 1 ? "review" : "reviews"}{" "}
                  · {demo ? "Sample data" : "Local history"} ·{" "}
                  {period.toLowerCase()}
                </small>
                {!demo && (
                  <p>
                    {visible.reduce(
                      (sum, r) => sum + (r.usage?.total_tokens || 0),
                      0,
                    )}{" "}
                    model tokens ·{" "}
                    {rated.length
                      ? rated.filter((i) => i.accepted).length +
                        " of " +
                        rated.length +
                        " suggestions marked useful"
                      : "No suggestions rated yet"}
                  </p>
                )}
              </div>
              <button className="primary" onClick={report}>
                <ArrowDownToLine size={17} />
                Download report
              </button>
            </section>
          )}
          {page === "Settings" && (
            <section className="panel settings">
              <h2>Integrations</h2>
              {health?.oauth && (
                <button
                  className="secondary my-3"
                  onClick={async () => {
                    await submit("/api/logout", {});
                    location.reload();
                  }}
                >
                  Sign out
                </button>
              )}
              <p>
                Credentials stay on your backend. Configure them in the
                project’s .env file.
              </p>
              {[
                {
                  icon: Github,
                  name: "GitHub",
                  status: health?.github_configured,
                  description: health?.app_mode
                    ? "GitHub App · " +
                      (health.webhooks
                        ? "Webhooks configured"
                        : "Webhooks off") +
                      " · " +
                      (health.auto_publish
                        ? "Auto-publish on"
                        : "Manual publishing")
                    : "Use a GitHub App for automation or a fine-grained token for manual reviews.",
                },
                {
                  icon: Sparkles,
                  name: health?.provider === "ollama" ? "Ollama" : "OpenAI",
                  status: health?.ai_configured,
                  description:
                    (health?.model || "OpenAI") +
                    " · Enable AI per review or authorize automatic AI by repository ID.",
                },
                {
                  icon: Terminal,
                  name: "Local API",
                  status: !!health,
                  description:
                    "Review database · " + (health?.database || "unavailable"),
                },
              ].map((x) => (
                <div className="setting-row" key={x.name}>
                  <x.icon size={22} />
                  <div>
                    <strong>{x.name}</strong>
                    <p>{x.description}</p>
                  </div>
                  <span
                    className={"status " + (x.status ? "approved" : "reviewed")}
                  >
                    {x.status ? "Configured" : "Not configured"}
                  </span>
                </div>
              ))}
              <div className="settings-note">
                <ShieldCheck size={20} />
                <p>
                  {health?.polling
                    ? "Open PRs are checked every five minutes. "
                    : ""}
                  Connect repositories in the local workspace to accept signed
                  events. Automatic and manual reviews use the same static
                  checks.{" "}
                  {health?.auto_ai
                    ? "Automatic AI is enabled for selected repositories."
                    : "Automatic AI is off."}
                </p>
              </div>
            </section>
          )}
          {page === "Documentation" && (
            <section className="panel settings">
              <h2>From code to confidence</h2>
              <p>Get your first review in three simple steps.</p>
              {[
                [
                  "01",
                  "Start the backend",
                  "Install backend/requirements.txt, then run python -m uvicorn backend.app.main:app --reload.",
                ],
                [
                  "02",
                  "Create a review",
                  "Click New review and paste code. Or configure GITHUB_TOKEN and enter a repository and pull request number.",
                ],
                [
                  "03",
                  "Explore your findings",
                  "Review severity, file locations and suggestions. Export a Markdown report from the Reports page.",
                ],
              ].map(([n, t, d]) => (
                <div className="doc-step" key={n}>
                  <span>{n}</span>
                  <div>
                    <h3>{t}</h3>
                    <p>{d}</p>
                  </div>
                </div>
              ))}
              <a
                className="text-button"
                href="/docs"
                target="_blank"
                rel="noreferrer"
              >
                Open API documentation <ExternalLink size={15} />
              </a>
            </section>
          )}
          {page === "Overview" && (
            <div className="insight-banner">
              <span className="insight-icon">
                <Sparkles size={21} />
              </span>
              <div>
                <strong>Good code gets better with a second look.</strong>
                <p>
                  Combine static analysis with AI to catch what traditional
                  tools might miss.
                </p>
              </div>
              <button onClick={() => setPage("Suggestions")}>
                Explore Suggestions
                <ArrowRight size={15} />
              </button>
            </div>
          )}
          <footer>
            <span>
              <ShieldCheck size={13} /> Built for better code. Designed for
              developers.
            </span>
            <span>
              CodeSentinel AI<span className="footer-dot">·</span>v0.3.0
            </span>
          </footer>
        </div>
      </main>
      {modal && (
        <div className="overlay" onClick={() => !busy && setModal(false)}>
          <section
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="new-review-heading"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-heading">
              <span className="modal-icon">
                <Sparkles size={23} />
              </span>
              <button
                aria-label="Close dialog"
                disabled={busy}
                onClick={() => setModal(false)}
              >
                <X size={20} />
              </button>
            </div>
            <h2 id="new-review-heading">A fresh perspective on your code.</h2>
            <p>
              Start a review to find bugs, security issues, and opportunities to
              improve.
            </p>
            {mode !== "repository" && (
              <div className="tabs">
                <button
                  className={mode === "code" ? "selected" : ""}
                  onClick={() => {
                    setMode("code");
                    setConsent(false);
                  }}
                >
                  <Code2 size={16} />
                  Paste code
                </button>
                <button
                  className={mode === "github" ? "selected" : ""}
                  onClick={() => {
                    setMode("github");
                    setConsent(false);
                  }}
                >
                  <Github size={16} />
                  GitHub pull request
                </button>
              </div>
            )}
            <form
              onSubmit={runReview}
              onChange={(event) => {
                if (!(
                  event.target instanceof HTMLInputElement &&
                  event.target.type === "checkbox"
                ))
                  setConsent(false);
              }}
            >
              {mode === "repository" ? (
                <div className="form-note">
                  <strong>{repo}</strong> · Review the default branch with
                  static checks for up to 100 files and 500 KB total. With AI
                  enabled, the provider receives the included source files.
                </div>
              ) : mode === "code" ? (
                <>
                  <label>
                    Review title
                    <input
                      required
                      value={title}
                      onChange={(e) => setTitle(e.target.value)}
                      maxLength={160}
                    />
                  </label>
                  <label>
                    Language
                    <select
                      value={suffix}
                      onChange={(e) => setSuffix(e.target.value)}
                    >
                      {Object.entries({
                        py: "Python",
                        js: "JavaScript",
                        jsx: "JSX",
                        ts: "TypeScript",
                        tsx: "TSX",
                        java: "Java",
                      }).map(([ext, name]) => (
                        <option key={ext} value={ext}>
                          {name}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Source code
                    <textarea
                      required
                      spellCheck={false}
                      value={code}
                      onChange={(e) => setCode(e.target.value)}
                      maxLength={100000}
                    />
                  </label>
                </>
              ) : (
                <>
                  <label>
                    Repository
                    <input
                      required
                      placeholder="owner/repository"
                      value={repo}
                      onChange={(e) => setRepo(e.target.value)}
                      pattern="[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"
                    />
                  </label>
                  <label>
                    Pull request number
                    <input
                      type="number"
                      min="1"
                      required
                      placeholder="128"
                      value={pr}
                      onChange={(e) => setPr(e.target.value)}
                    />
                  </label>
                  <div className="form-note">
                    Checks up to 20 changed files. Findings focus on added
                    lines. If a patch is missing, the report marks full-file
                    results as partial.
                  </div>
                </>
              )}
              <label className="checkbox">
                <input
                  type="checkbox"
                  disabled={!health?.ai_configured}
                  checked={ai}
                  onChange={(e) => {
                    setAi(e.target.checked);
                    setConsent(false);
                  }}
                />
                <span>
                  Include AI analysis{" "}
                  <small>
                    {health?.ai_configured
                      ? health.model
                      : "Configure OpenAI or Ollama first"}
                  </small>
                </span>
                <Sparkles size={17} />
              </label>
              {ai && (
                <label className="checkbox consent">
                  <input
                    type="checkbox"
                    required
                    checked={consent}
                    onChange={(e) => setConsent(e.target.checked)}
                  />
                  <span>
                    I authorize sending all included files and related code
                    context to{" "}
                    {health?.provider === "ollama" ? "Ollama" : "OpenAI"} for
                    this review.
                  </span>
                </label>
              )}
              {error && (
                <div className="error" role="alert">
                  {error}
                </div>
              )}
              <div className="modal-footer">
                <span>
                  <LockKeyhole size={13} />
                  {ai
                    ? "Shared only with your consent"
                    : "Code is analyzed locally"}
                </span>
                <button type="submit" className="primary" disabled={busy}>
                  {busy ? (
                    <LoaderCircle size={16} className="spin" />
                  ) : (
                    <Sparkles size={16} />
                  )}{" "}
                  {busy ? "Analyzing code…" : "Start review"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
      {selected && (
        <div className="overlay" onClick={() => setSelected(null)}>
          <section
            className="modal detail-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="review-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="detail-top">
              <span className="eyebrow">
                {selected.demo
                  ? "SAMPLE REVIEW"
                  : selected.status === "Skipped"
                    ? "NO SUPPORTED FILES"
                    : "REVIEW COMPLETE"}
              </span>
              <button
                aria-label="Close review"
                onClick={() => setSelected(null)}
              >
                <X size={20} />
              </button>
            </div>
            <h2 id="review-title">{selected.title}</h2>
            <p>
              {selected.repository} · {selected.files}{" "}
              {selected.files === 1 ? "file" : "files"} analyzed ·{" "}
              {selected.engines.join(" + ")}
            </p>
            <div className="detail-summary">
              <span className="status reviewed">
                <CheckCheck size={14} />
                {selected.status}
              </span>
              <span>
                {selected.issues.length}{" "}
                {selected.issues.length === 1 ? "finding" : "findings"}
              </span>
            </div>{" "}
            {!!selected.skipped?.length && (
              <p>Skipped files · {selected.skipped.join(", ")}</p>
            )}
            {selected.incomplete?.map((item) => (
              <p key={item} role="alert" className="text-amber-800">
                {item}
              </p>
            ))}
            {selected.latency_ms !== undefined && (
              <p className="mb-3">
                Elapsed · {(selected.latency_ms / 1000).toFixed(2)} s{" "}
                {selected.usage?.total_tokens !== undefined && (
                  <>
                    {" "}
                    · {selected.usage.model} · {selected.usage.total_tokens}{" "}
                    tokens{" "}
                    {selected.usage.estimated_usd !== undefined && (
                      <> · Estimated ${selected.usage.estimated_usd}</>
                    )}
                  </>
                )}
              </p>
            )}
            {selected.sha && !!selected.number && selected.files > 0 && (
              <button
                className="primary mb-4"
                onClick={async () => {
                  if (
                    !window.confirm(
                      "Publish this summary, up to 30 findings and up to 10 inline comments on " +
                        selected.repository +
                        " #" +
                        selected.number +
                        "?",
                    )
                  )
                    return;
                  try {
                    await submit(
                      "/api/reviews/" + selected.id + "/publish",
                      {},
                    );
                    setToast("Published on GitHub");
                  } catch (e) {
                    setToast(String(e));
                  }
                }}
              >
                Publish GitHub review
              </button>
            )}
            <div className="detail-findings">
              {selected.issues.map((i, n) => (
                <article key={n}>
                  <div>
                    <span className={"issue-badge " + i.severity.toLowerCase()}>
                      {i.severity}
                    </span>
                    <small>
                      {i.category} · {i.source}
                    </small>
                  </div>
                  <h3>{i.title}</h3>
                  <code>
                    <FileCode2 size={13} />
                    {i.file}:{i.line}
                  </code>
                  <div className="suggestion">
                    <Sparkles size={16} />
                    <p>{i.suggestion}</p>
                  </div>
                  {!selected.demo && (
                    <div className="flex items-center gap-2 mt-3">
                      <span>Would you use this suggestion?</span>
                      {[true, false].map((choice) => (
                        <button
                          key={String(choice)}
                          className={
                            i.accepted === choice ? "primary" : "secondary"
                          }
                          aria-pressed={i.accepted === choice}
                          onClick={async () => {
                            try {
                              const updated = await submit(
                                "/api/reviews/" +
                                  selected.id +
                                  "/feedback/" +
                                  n,
                                { accepted: choice },
                              );
                              setSelected(updated);
                              setReviews((prev) =>
                                prev.map((row) =>
                                  row.id === updated.id ? updated : row,
                                ),
                              );
                            } catch (err) {
                              setToast(String(err));
                            }
                          }}
                        >
                          {choice ? "Yes" : "No"}
                        </button>
                      ))}
                    </div>
                  )}
                </article>
              ))}
              {!selected.issues.length && (
                <div className="empty">
                  <ShieldCheck size={32} />
                  <h3>
                    {selected.status === "Partial"
                      ? "Review incomplete"
                      : "No findings detected"}
                  </h3>
                  <p>
                    {selected.status === "Partial"
                      ? "Resolve the skipped or unavailable checks above before relying on this report."
                      : "The completed checks found no issues. Human review is still recommended."}
                  </p>
                </div>
              )}
            </div>
            <button
              className="secondary"
              onClick={() =>
                download(
                  "review-" + selected.id + ".md",
                  `# ${selected.title}\n\n${selected.demo ? "Sample review\n\n" : ""}${notes(selected)}\n\n` +
                    selected.issues
                      .map(
                        (i) =>
                          `## ${i.severity}: ${i.title}\n${i.file}:${i.line}\n\n${i.suggestion}`,
                      )
                      .join("\n\n"),
                )
              }
            >
              <ArrowDownToLine size={16} />
              Download review
            </button>
          </section>
        </div>
      )}
      {toast && (
        <div className="toast" role="status">
          <Check size={17} />
          {toast}
          <button
            aria-label="Dismiss notification"
            onClick={() => setToast("")}
          >
            <X size={15} />
          </button>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
