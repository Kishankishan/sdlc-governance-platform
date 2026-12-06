# Multi-Agent Council-Based SDLC Governance Platform

An enterprise-grade AI-Driven DevSecOps & Continuous SDLC Compliance Platform featuring a **49-agent, 7-council architecture**, **3D Versioned Blackboard**, **Two-Tier Session Recording**, **Human-in-the-Loop Governance**, a **FastAPI + LangGraph Backend**, an **Enterprise Web Dashboard**, and a **VS Code Extension**.

## Architecture Overview

- **Layer 1 — Developer Interface**: VS Code Extension (`vscode-extension/`) & Enterprise Web Dashboard (`web-dashboard/`)
- **Layer 2 — Secure API & Identity**: FastAPI with JWT/OAuth2/OIDC, 7-Role RBAC, Tenant Isolation, Rate Limiting, Security Headers
- **Layer 3 & 4 — AI Governance Engine**:
  - **System-Level Core (3 Agents)**: High-Level Orchestration Agent, Central Memory Maintenance & Update Agent, High-Level Session Recording Agent
  - **7 Specialized SDLC Councils (46 Agents)**:
    1. Requirement Analysis Council (6 — Collaborative)
    2. Design Analysis Council (8 — Hybrid)
    3. Code / Development Review Council (8 — Hybrid)
    4. Testing & Security Analysis Council (7 — Competitive Blue/Red)
    5. CI/CD Enforcement Council (4 — Rule-Based)
    6. Release Readiness Council (7 — Structured Verification)
    7. Auditor Council (6 — Hybrid)
- **Layer 5 — Data & Async Processing**: PostgreSQL 16+ (`JSONB` + `pgvector`), Redis, Celery/Async Workers
- **Layer 6 — Policy & DevSecOps**: Open Policy Agent (`policies/sdlc_governance.rego`), Semgrep, Gitleaks, Trivy, `pip-audit`, Syft, OWASP ZAP

## Quick Start (Local Development)

### 1. Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Run Backend Tests
```bash
cd backend
pytest -v
```

### 3. Web Dashboard
```bash
cd web-dashboard
npm install
npm run dev
```

### 4. VS Code Extension
```bash
cd vscode-extension
npm install
npm run compile
```

### 5. Docker Compose (Full Production Stack)
```bash
cp .env.example .env
docker compose up --build
```
