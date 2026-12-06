import * as crypto from "crypto";
import * as vscode from "vscode";

const SECRET_TOKEN_KEY = "sdlcGovernance.accessToken";

export class SidebarProvider implements vscode.WebviewViewProvider {
  public static readonly viewType = "sdlcGovernance.sidebar";
  private _view?: vscode.WebviewView;

  constructor(private readonly _context: vscode.ExtensionContext) {}

  private getApiUrl(): string {
    return vscode.workspace.getConfiguration("sdlcGovernance").get<string>("apiUrl") || "http://localhost:8000/api/v1";
  }

  public resolveWebviewView(webviewView: vscode.WebviewView): void {
    this._view = webviewView;
    webviewView.webview.options = {
      enableScripts: true,
      localResourceRoots: [this._context.extensionUri],
    };

    webviewView.webview.html = this._getHtml(webviewView.webview);

    const listener = webviewView.webview.onDidReceiveMessage(async (msg) => {
      if (!msg || typeof msg.type !== "string") {
        return;
      }
      switch (msg.type) {
        case "loginCommand":
          await vscode.commands.executeCommand("sdlcGovernance.login");
          break;
        case "refresh":
          await this.refresh();
          break;
        case "runCouncil":
          if (typeof msg.councilId === "string" && typeof msg.projectId === "string") {
            await this.runCouncil(msg.projectId, msg.councilId);
          }
          break;
        case "logout":
          await this._context.secrets.delete(SECRET_TOKEN_KEY);
          await this.refresh();
          break;
      }
    });

    webviewView.onDidDispose(() => listener.dispose());
    void this.refresh();
  }

  public async authenticate(email: string, password: string): Promise<void> {
    try {
      const res = await fetch(`${this.getApiUrl()}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!res.ok) {
        vscode.window.showErrorMessage("SDLC Governance: Invalid credentials.");
        return;
      }
      const data = (await res.json()) as { access_token: string };
      await this._context.secrets.store(SECRET_TOKEN_KEY, data.access_token);
      vscode.window.showInformationMessage("SDLC Governance: Signed in successfully.");
      await this.refresh();
    } catch (err) {
      vscode.window.showErrorMessage(`SDLC Governance connection error: ${String(err)}`);
    }
  }

  public async refresh(): Promise<void> {
    if (!this._view) {
      return;
    }
    const token = await this._context.secrets.get(SECRET_TOKEN_KEY);
    const workspaceName = vscode.workspace.workspaceFolders?.[0]?.name || "No Workspace";

    if (!token) {
      this._view.webview.postMessage({
        type: "state",
        authenticated: false,
        workspaceName,
      });
      return;
    }

    try {
      const projectsRes = await fetch(`${this.getApiUrl()}/projects`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!projectsRes.ok) {
        throw new Error("Session expired");
      }
      const projects = (await projectsRes.json()) as { id: string; name: string }[];
      const activeProject = projects[0];
      let dashboard = null;
      if (activeProject) {
        const dashRes = await fetch(`${this.getApiUrl()}/projects/${activeProject.id}/dashboard`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (dashRes.ok) {
          dashboard = await dashRes.json();
        }
      }
      this._view.webview.postMessage({
        type: "state",
        authenticated: true,
        workspaceName,
        project: activeProject || null,
        dashboard,
      });
    } catch {
      this._view.webview.postMessage({
        type: "state",
        authenticated: false,
        workspaceName,
      });
    }
  }

  private async runCouncil(projectId: string, councilId: string): Promise<void> {
    const token = await this._context.secrets.get(SECRET_TOKEN_KEY);
    if (!token) {
      return;
    }
    const res = await fetch(`${this.getApiUrl()}/councils/projects/${projectId}/run`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        council_id: councilId,
        artifact_context: { workspace: vscode.workspace.workspaceFolders?.[0]?.name || "local" },
      }),
    });
    if (res.ok) {
      const data = (await res.json()) as { summary: string };
      vscode.window.showInformationMessage(`SDLC Governance: ${data.summary}`);
      await this.refresh();
    } else {
      vscode.window.showErrorMessage("Failed to execute council.");
    }
  }

  private _getHtml(webview: vscode.Webview): string {
    const nonce = crypto.randomBytes(16).toString("hex");
    return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src ${webview.cspSource} 'unsafe-inline'; script-src 'nonce-${nonce}';" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SDLC Governance</title>
  <style>
    body { font-family: var(--vscode-font-family); font-size: 12px; color: var(--vscode-foreground); padding: 10px; }
    .header { font-weight: 600; font-size: 13px; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; }
    .card { border: 1px solid var(--vscode-panel-border); border-radius: 4px; padding: 8px; margin-bottom: 8px; }
    .label { font-size: 10px; text-transform: uppercase; color: var(--vscode-descriptionForeground); }
    .val { font-size: 16px; font-weight: 600; margin-top: 2px; }
    .btn { width: 100%; padding: 6px 8px; margin-top: 4px; border: 1px solid var(--vscode-button-border, transparent); background: var(--vscode-button-background); color: var(--vscode-button-foreground); border-radius: 3px; cursor: pointer; text-align: left; font-size: 12px; }
    .btn:hover { background: var(--vscode-button-hoverBackground); }
    .btn-sec { background: var(--vscode-button-secondaryBackground); color: var(--vscode-button-secondaryForeground); }
    .section-title { font-weight: 600; margin: 10px 0 4px; font-size: 11px; text-transform: uppercase; color: var(--vscode-descriptionForeground); }
  </style>
</head>
<body>
  <div class="header">
    <span>SDLC Governance</span>
    <span id="ws-name" style="font-size:11px;opacity:0.8"></span>
  </div>
  <div id="app">Loading...</div>

  <script nonce="${nonce}">
    const vscode = acquireVsCodeApi();
    let currentProjectId = "";

    const COUNCILS = [
      ["requirement_analysis", "1. Requirement Analysis (6)"],
      ["design_analysis", "2. Design Analysis (8)"],
      ["code_review", "3. Code Review (8)"],
      ["testing_security", "4. Testing & Security (7)"],
      ["cicd_enforcement", "5. CI/CD Enforcement (4)"],
      ["release_readiness", "6. Release Readiness (7)"],
      ["auditor", "7. Auditor Council (6)"]
    ];

    window.addEventListener("message", (event) => {
      const msg = event.data;
      if (msg.type !== "state") return;
      document.getElementById("ws-name").textContent = msg.workspaceName || "";
      const root = document.getElementById("app");

      if (!msg.authenticated) {
        root.innerHTML = '<div class="card"><div class="label">Status</div><p>Sign in to connect to your SDLC Governance backend.</p><button class="btn" id="login-btn">Sign In</button></div>';
        document.getElementById("login-btn").addEventListener("click", () => vscode.postMessage({ type: "loginCommand" }));
        return;
      }

      currentProjectId = msg.project ? msg.project.id : "";
      const d = msg.dashboard || { compliance_score: 100, traceability_pct: 100, open_findings: 0, pending_approvals: 0, central_blackboard_version: 1 };

      let html = '<div class="card"><div class="label">Project</div><div class="val">' + (msg.project ? msg.project.name : "None") + '</div></div>';
      html += '<div class="card"><div class="label">Compliance · Traceability · Findings</div><div class="val">' + d.compliance_score + '% · ' + d.traceability_pct + '% · ' + d.open_findings + ' open</div></div>';
      html += '<div class="card"><div class="label">Pending Approvals · Central BB</div><div class="val">' + d.pending_approvals + ' pending · v' + d.central_blackboard_version + '</div></div>';

      html += '<div class="section-title">7 SDLC Councils (49 Agents)</div>';
      for (const [id, label] of COUNCILS) {
        html += '<button class="btn btn-sec council-btn" data-id="' + id + '">Run ' + label + '</button>';
      }

      html += '<div class="section-title">Governance & Settings</div>';
      html += '<button class="btn btn-sec" id="refresh-btn">Refresh Status</button>';
      html += '<button class="btn btn-sec" id="logout-btn">Sign Out</button>';

      root.innerHTML = html;
      document.querySelectorAll(".council-btn").forEach((el) => {
        el.addEventListener("click", () => vscode.postMessage({ type: "runCouncil", councilId: el.dataset.id, projectId: currentProjectId }));
      });
      document.getElementById("refresh-btn").addEventListener("click", () => vscode.postMessage({ type: "refresh" }));
      document.getElementById("logout-btn").addEventListener("click", () => vscode.postMessage({ type: "logout" }));
    });
  </script>
</body>
</html>`;
  }
}
