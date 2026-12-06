import { useEffect, useState } from "react";
import {
  Activity,
  CheckCircle2,
  Database,
  FileCheck2,
  GitBranch,
  Layers,
  Moon,
  Play,
  Shield,
  ShieldAlert,
  Sun,
} from "lucide-react";
import { apiRequest } from "./api";

type TabId = "overview" | "councils" | "findings" | "requirements" | "approvals" | "blackboard";

interface CouncilDef {
  id: string;
  name: string;
  operating_mode: string;
  purpose: string;
  agent_count: number;
  agents: { id: string; name: string; sub_team: string; description: string }[];
}

export default function App() {
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [tab, setTab] = useState<TabId>("overview");
  const [token, setToken] = useState<string>("");
  const [email, setEmail] = useState("admin@enterprise.dev");
  const [password, setPassword] = useState("EnterprisePass123!");
  const [orgName, setOrgName] = useState("Enterprise Corp");
  const [authError, setAuthError] = useState("");

  const [projects, setProjects] = useState<{ id: string; name: string }[]>([]);
  const [projectId, setProjectId] = useState<string>("");
  const [dashboard, setDashboard] = useState<any>(null);
  const [roster, setRoster] = useState<{ total_agents: number; councils: CouncilDef[] } | null>(null);
  const [findings, setFindings] = useState<any[]>([]);
  const [requirements, setRequirements] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [blackboard, setBlackboard] = useState<any[]>([]);
  const [busyCouncil, setBusyCouncil] = useState<string>("");
  const [severityFilter, setSeverityFilter] = useState<string>("All");
  const [statusMessage, setStatusMessage] = useState<string>("");

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  useEffect(() => {
    apiRequest<{ total_agents: number; councils: CouncilDef[] }>("/councils/roster")
      .then(setRoster)
      .catch(() => {});
  }, []);

  async function handleAuth(mode: "login" | "register") {
    setAuthError("");
    try {
      const endpoint = mode === "login" ? "/auth/login" : "/auth/register";
      const body =
        mode === "login"
          ? { email, password }
          : { org_name: orgName, email, full_name: "Governance Admin", password, role: "Organization Admin" };
      const res = await apiRequest<{ access_token: string }>(endpoint, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setToken(res.access_token);
      await loadProjects(res.access_token);
    } catch (e: any) {
      setAuthError(e.message);
    }
  }

  async function loadProjects(authToken: string) {
    const list = await apiRequest<{ id: string; name: string }[]>("/projects", {}, authToken);
    if (list.length === 0) {
      const created = await apiRequest<{ id: string; name: string }>(
        "/projects",
        {
          method: "POST",
          body: JSON.stringify({ name: "Core Platform", description: "Primary governed repository" }),
        },
        authToken
      );
      setProjects([created]);
      setProjectId(created.id);
      await refreshProjectData(created.id, authToken);
    } else {
      setProjects(list);
      setProjectId(list[0].id);
      await refreshProjectData(list[0].id, authToken);
    }
  }

  async function refreshProjectData(pid: string, authToken = token) {
    if (!pid || !authToken) return;
    const [dash, fnd, reqs, app, bb] = await Promise.all([
      apiRequest<any>(`/projects/${pid}/dashboard`, {}, authToken),
      apiRequest<any[]>(`/findings/projects/${pid}`, {}, authToken),
      apiRequest<any[]>(`/projects/${pid}/requirements`, {}, authToken),
      apiRequest<any[]>(`/approvals/projects/${pid}`, {}, authToken),
      apiRequest<any[]>(`/blackboard/projects/${pid}/central`, {}, authToken),
    ]);
    setDashboard(dash);
    setFindings(fnd);
    setRequirements(reqs);
    setApprovals(app);
    setBlackboard(bb);
  }

  async function runCouncil(councilId: string) {
    if (!projectId) return;
    setBusyCouncil(councilId);
    setStatusMessage("");
    try {
      const res = await apiRequest<any>(
        `/councils/projects/${projectId}/run`,
        {
          method: "POST",
          body: JSON.stringify({ council_id: councilId, artifact_context: { branch: "main" } }),
        },
        token
      );
      setStatusMessage(res.summary);
      await refreshProjectData(projectId);
    } catch (e: any) {
      setStatusMessage(e.message);
    } finally {
      setBusyCouncil("");
    }
  }

  async function decideApproval(approvalId: string, decision: "Approved" | "Rejected") {
    await apiRequest(
      `/approvals/${approvalId}/decide`,
      {
        method: "POST",
        body: JSON.stringify({ decision, decision_note: `Decided via Enterprise Dashboard` }),
      },
      token
    );
    await refreshProjectData(projectId);
  }

  async function compileEvidence() {
    const bundle = await apiRequest<any>(
      `/audit/projects/${projectId}/evidence/compile`,
      { method: "POST" },
      token
    );
    setStatusMessage(`Compiled Evidence Bundle ${bundle.id.slice(0, 8)} (Hash: ${bundle.bundle_hash.slice(0, 12)}...)`);
  }

  if (!token) {
    return (
      <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
        <div className="card" style={{ width: 380 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 16 }}>
            <Shield size={20} color="var(--accent)" />
            <div>
              <div style={{ fontWeight: 600, fontSize: 16 }}>SDLC Governance Platform</div>
              <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                Multi-Agent Council Compliance Portal
              </div>
            </div>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <input value={orgName} onChange={(e) => setOrgName(e.target.value)} placeholder="Organization Name" />
            <input value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Work Email" />
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Password"
            />
            {authError && <div style={{ color: "var(--critical)", fontSize: 12 }}>{authError}</div>}
            <div style={{ display: "flex", gap: 8, marginTop: 4 }}>
              <button className="btn btn-primary" style={{ flex: 1, justifyContent: "center" }} onClick={() => handleAuth("login")}>
                Sign In
              </button>
              <button className="btn" style={{ flex: 1, justifyContent: "center" }} onClick={() => handleAuth("register")}>
                Register Org
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const filteredFindings =
    severityFilter === "All" ? findings : findings.filter((f) => f.severity === severityFilter);

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <Shield size={18} color="var(--accent)" />
          <div>
            <div className="brand-title">SDLC Governance</div>
            <div className="brand-sub">{roster ? `${roster.total_agents} Agents Active` : "49-Agent Engine"}</div>
          </div>
        </div>

        <button className={`nav-item ${tab === "overview" ? "active" : ""}`} onClick={() => setTab("overview")}>
          <Activity size={15} /> Overview
        </button>
        <button className={`nav-item ${tab === "councils" ? "active" : ""}`} onClick={() => setTab("councils")}>
          <Layers size={15} /> 7 SDLC Councils
        </button>
        <button className={`nav-item ${tab === "findings" ? "active" : ""}`} onClick={() => setTab("findings")}>
          <ShieldAlert size={15} /> Findings & Security
        </button>
        <button className={`nav-item ${tab === "requirements" ? "active" : ""}`} onClick={() => setTab("requirements")}>
          <GitBranch size={15} /> REQ-ID Traceability
        </button>
        <button className={`nav-item ${tab === "approvals" ? "active" : ""}`} onClick={() => setTab("approvals")}>
          <CheckCircle2 size={15} /> Human Approvals ({approvals.filter((a) => a.status === "Pending").length})
        </button>
        <button className={`nav-item ${tab === "blackboard" ? "active" : ""}`} onClick={() => setTab("blackboard")}>
          <Database size={15} /> 3D Blackboard & Audit
        </button>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <select
              value={projectId}
              onChange={(e) => {
                setProjectId(e.target.value);
                refreshProjectData(e.target.value);
              }}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            {statusMessage && <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>{statusMessage}</span>}
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <button className="btn" onClick={compileEvidence}>
              <FileCheck2 size={14} /> Compile Evidence Bundle
            </button>
            <button className="btn" onClick={() => setTheme(theme === "light" ? "dark" : "light")} aria-label="Toggle theme">
              {theme === "light" ? <Moon size={14} /> : <Sun size={14} />}
            </button>
          </div>
        </header>

        <main className="content">
          {tab === "overview" && dashboard && (
            <>
              <div className="grid-4">
                <div className="card">
                  <div className="card-title">Compliance Score</div>
                  <div className="metric-value">{dashboard.compliance_score}%</div>
                </div>
                <div className="card">
                  <div className="card-title">REQ-ID Traceability</div>
                  <div className="metric-value">{dashboard.traceability_pct}%</div>
                </div>
                <div className="card">
                  <div className="card-title">Open Findings</div>
                  <div className="metric-value">{dashboard.open_findings}</div>
                </div>
                <div className="card">
                  <div className="card-title">Central Blackboard</div>
                  <div className="metric-value">v{dashboard.central_blackboard_version}</div>
                </div>
              </div>

              <div className="card">
                <div style={{ fontWeight: 600, marginBottom: 12 }}>Recent Council Executions</div>
                <table>
                  <thead>
                    <tr>
                      <th>Council</th>
                      <th>Status</th>
                      <th>Summary</th>
                    </tr>
                  </thead>
                  <tbody>
                    {dashboard.recent_councils.map((c: any) => (
                      <tr key={c.id}>
                        <td style={{ fontWeight: 500 }}>{c.council_name}</td>
                        <td>
                          <span className={`badge ${c.status === "Completed" ? "badge-success" : "badge-warning"}`}>
                            {c.status}
                          </span>
                        </td>
                        <td style={{ color: "var(--text-secondary)" }}>{c.summary}</td>
                      </tr>
                    ))}
                    {dashboard.recent_councils.length === 0 && (
                      <tr>
                        <td colSpan={3} style={{ color: "var(--text-muted)" }}>
                          No council executions yet. Run a council from the 7 SDLC Councils tab.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </>
          )}

          {tab === "councils" && roster && (
            <div style={{ display: "grid", gap: 14 }}>
              {roster.councils.map((c) => (
                <div key={c.id} className="card">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                    <div>
                      <div style={{ fontWeight: 600, fontSize: 15 }}>
                        {c.name}{" "}
                        <span className="badge badge-neutral" style={{ marginLeft: 8 }}>
                          {c.operating_mode} · {c.agent_count} Agents
                        </span>
                      </div>
                      <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 2 }}>{c.purpose}</div>
                    </div>
                    <button
                      className="btn btn-primary"
                      disabled={busyCouncil === c.id}
                      onClick={() => runCouncil(c.id)}
                    >
                      <Play size={13} /> {busyCouncil === c.id ? "Running..." : "Run Council"}
                    </button>
                  </div>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 10 }}>
                    {c.agents.map((a) => (
                      <span key={a.id} className="badge badge-neutral" title={a.description}>
                        {a.name} ({a.sub_team})
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}

          {tab === "findings" && (
            <div className="card">
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 12 }}>
                <div style={{ fontWeight: 600 }}>Security & Code Quality Findings</div>
                <select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)}>
                  <option value="All">All Severities</option>
                  <option value="Critical">Critical</option>
                  <option value="High">High</option>
                  <option value="Medium">Medium</option>
                  <option value="Low">Low</option>
                </select>
              </div>
              <table>
                <thead>
                  <tr>
                    <th>Severity</th>
                    <th>Title</th>
                    <th>Tool</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredFindings.map((f) => (
                    <tr key={f.id}>
                      <td>
                        <span
                          className={`badge ${
                            f.severity === "Critical"
                              ? "badge-critical"
                              : f.severity === "High"
                              ? "badge-warning"
                              : "badge-neutral"
                          }`}
                        >
                          {f.severity}
                        </span>
                      </td>
                      <td>{f.title}</td>
                      <td>{f.source_tool}</td>
                      <td>{f.status}</td>
                    </tr>
                  ))}
                  {filteredFindings.length === 0 && (
                    <tr>
                      <td colSpan={4} style={{ color: "var(--text-muted)" }}>
                        No findings matching filter.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}

          {tab === "requirements" && (
            <div className="card">
              <div style={{ fontWeight: 600, marginBottom: 12 }}>REQ-ID Traceability Matrix</div>
              <table>
                <thead>
                  <tr>
                    <th>REQ-ID</th>
                    <th>Title</th>
                    <th>Category</th>
                    <th>Linked Tests</th>
                  </tr>
                </thead>
                <tbody>
                  {requirements.map((r) => (
                    <tr key={r.id}>
                      <td style={{ fontWeight: 600 }}>{r.req_id}</td>
                      <td>{r.title}</td>
                      <td>{r.nfr_category}</td>
                      <td>{(r.linked_tests || []).join(", ") || "Unlinked"}</td>
                    </tr>
                  ))}
                  {requirements.length === 0 && (
                    <tr>
                      <td colSpan={4} style={{ color: "var(--text-muted)" }}>
                        No requirements registered yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}

          {tab === "approvals" && (
            <div className="card">
              <div style={{ fontWeight: 600, marginBottom: 12 }}>Human-in-the-Loop Approval Queue</div>
              <table>
                <thead>
                  <tr>
                    <th>Action</th>
                    <th>Requested By</th>
                    <th>Status</th>
                    <th>Decision</th>
                  </tr>
                </thead>
                <tbody>
                  {approvals.map((a) => (
                    <tr key={a.id}>
                      <td>
                        <div style={{ fontWeight: 500 }}>{a.title}</div>
                        <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>{a.description}</div>
                      </td>
                      <td>{a.requested_by}</td>
                      <td>
                        <span className={`badge ${a.status === "Approved" ? "badge-success" : "badge-warning"}`}>
                          {a.status}
                        </span>
                      </td>
                      <td>
                        {a.status === "Pending" && (
                          <div style={{ display: "flex", gap: 6 }}>
                            <button className="btn btn-primary" onClick={() => decideApproval(a.id, "Approved")}>
                              Approve
                            </button>
                            <button className="btn" onClick={() => decideApproval(a.id, "Rejected")}>
                              Reject
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {tab === "blackboard" && (
            <div className="card">
              <div style={{ fontWeight: 600, marginBottom: 12 }}>Central 3D Blackboard Snapshot Stack</div>
              <table>
                <thead>
                  <tr>
                    <th>Version</th>
                    <th>Committed By</th>
                    <th>Reason</th>
                    <th>Version Hash</th>
                  </tr>
                </thead>
                <tbody>
                  {blackboard.map((b) => (
                    <tr key={b.id}>
                      <td style={{ fontWeight: 600 }}>v{b.version_number}</td>
                      <td>{b.committed_by_agent}</td>
                      <td>{b.reason}</td>
                      <td style={{ fontFamily: "monospace", fontSize: 12 }}>{b.version_hash.slice(0, 16)}...</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
