import * as vscode from "vscode";
import { SidebarProvider } from "./providers/sidebarProvider";

export function activate(context: vscode.ExtensionContext): void {
  if (!vscode.workspace.isTrusted) {
    vscode.window.showWarningMessage(
      "SDLC Governance: Workspace is untrusted. Repository analysis is restricted until workspace trust is granted."
    );
  }

  const sidebarProvider = new SidebarProvider(context);

  context.subscriptions.push(
    vscode.window.registerWebviewViewProvider(SidebarProvider.viewType, sidebarProvider, {
      webviewOptions: { retainContextWhenHidden: true },
    }),
    vscode.commands.registerCommand("sdlcGovernance.refresh", () => {
      sidebarProvider.refresh();
    }),
    vscode.commands.registerCommand("sdlcGovernance.login", async () => {
      const email = await vscode.window.showInputBox({ prompt: "Enter SDLC Governance email" });
      if (!email) {
        return;
      }
      const password = await vscode.window.showInputBox({
        prompt: "Enter password",
        password: true,
      });
      if (!password) {
        return;
      }
      await sidebarProvider.authenticate(email, password);
    })
  );
}

export function deactivate(): void {}
