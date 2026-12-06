"""Complete 49-Agent Roster across System-Level Core and 7 SDLC Councils."""

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass(frozen=True)
class AgentDefinition:
    id: str
    name: str
    council_id: str
    sub_team: str  # Core, Local Overhead, Collaborative, Competitive, Blue Team, Red Team, Worker
    description: str


@dataclass(frozen=True)
class CouncilDefinition:
    id: str
    name: str
    operating_mode: str
    purpose: str
    agents: List[AgentDefinition] = field(default_factory=list)


SYSTEM_CORE_AGENTS: List[AgentDefinition] = [
    AgentDefinition(
        id="sys_high_level_orchestrator",
        name="High-Level Orchestration Agent",
        council_id="system_core",
        sub_team="Core",
        description="Central router, deterministic policy validator, and deep-reasoning escalation handler.",
    ),
    AgentDefinition(
        id="sys_central_memory_maintainer",
        name="Central Memory Maintenance & Update Agent",
        council_id="system_core",
        sub_team="Core",
        description="Sole writer authorized to commit versioned snapshots to the Central 3D Blackboard.",
    ),
    AgentDefinition(
        id="sys_high_level_session_recorder",
        name="High-Level Session Recording Agent",
        council_id="system_core",
        sub_team="Core",
        description="Logs final council decisions and consolidated executive reasoning.",
    ),
]


COUNCIL_DEFINITIONS: List[CouncilDefinition] = [
    CouncilDefinition(
        id="requirement_analysis",
        name="Requirement Analysis Council",
        operating_mode="Collaborative",
        purpose="Resolve ambiguities, identify scope gaps, model trade-offs, and assign traceable REQ-IDs.",
        agents=[
            AgentDefinition("req_local_orchestrator", "Req Local Orchestrator", "requirement_analysis", "Local Overhead", "Rule-based local router with escalation."),
            AgentDefinition("req_local_recorder", "Req Low-Level Session Recorder", "requirement_analysis", "Local Overhead", "Logs all internal requirement debates and votes."),
            AgentDefinition("req_ambiguity_analyst", "Ambiguity & Goal Alignment Analyst", "requirement_analysis", "Collaborative", "Resolves vague requirements against core project vision."),
            AgentDefinition("req_scope_gap_analyst", "Scope & Gap Analyst", "requirement_analysis", "Collaborative", "Identifies missing or incomplete requirements."),
            AgentDefinition("req_tradeoff_modeler", "Stakeholder Trade-Off Modeler", "requirement_analysis", "Collaborative", "Projects outcomes for conflicting stakeholder priorities."),
            AgentDefinition("req_nfr_traceability", "NFR, Acceptance Criteria & Traceability Specialist", "requirement_analysis", "Collaborative", "Defines NFRs, pass/fail criteria, and assigns REQ-IDs."),
        ],
    ),
    CouncilDefinition(
        id="design_analysis",
        name="Design Analysis Council",
        operating_mode="Hybrid (Collab + Comp)",
        purpose="Evaluate architecture modularity, database schemas, STRIDE threats, and design drift.",
        agents=[
            AgentDefinition("design_local_orchestrator", "Design Local Orchestrator", "design_analysis", "Local Overhead", "Manages iterative Collab <-> Comp refinement loop."),
            AgentDefinition("design_local_recorder", "Design Low-Level Session Recorder", "design_analysis", "Local Overhead", "Logs design critiques and threat modeling sessions."),
            AgentDefinition("design_arch_modularity", "Architecture & Modularity Designer", "design_analysis", "Collaborative", "Evaluates coupling, modularity, and patterns."),
            AgentDefinition("design_db_schema", "Database & State Schema Architect", "design_analysis", "Collaborative", "Normalizes database schemas and enforces relational integrity."),
            AgentDefinition("design_nfr_optimizer", "NFR & Target-Device Optimizer", "design_analysis", "Collaborative", "Ensures designs perform across target hardware."),
            AgentDefinition("design_stride_red", "STRIDE Threat Modeler (Red)", "design_analysis", "Competitive", "Runs automated STRIDE threat modeling on specs."),
            AgentDefinition("design_drift_auditor", "Design Checklist & Drift Auditor (Red)", "design_analysis", "Competitive", "Cross-checks design against standards and REQ-IDs."),
            AgentDefinition("design_complexity_challenger", "Complexity Challenger (Red)", "design_analysis", "Competitive", "Flags premature over-engineering."),
        ],
    ),
    CouncilDefinition(
        id="code_review",
        name="Code / Development Review Council",
        operating_mode="Hybrid (Comp + Collab)",
        purpose="Audit secure coding, OSS licenses, technical debt, performance bottlenecks, and draft patches.",
        agents=[
            AgentDefinition("code_local_orchestrator", "Code Local Orchestrator", "code_review", "Local Overhead", "Routes PRs and coordinates Comp <-> Collab review."),
            AgentDefinition("code_local_recorder", "Code Low-Level Session Recorder", "code_review", "Local Overhead", "Logs code review findings and patch proposals."),
            AgentDefinition("code_secure_oss_red", "Secure Coding & OSS License Red-Teamer", "code_review", "Competitive", "Flags SQLi, XSS, weak auth, and restrictive OSS licenses."),
            AgentDefinition("code_tech_debt_red", "Technical Debt & Etiquette Challenger", "code_review", "Competitive", "Detects hardcoded values, skipped validation, and duplication."),
            AgentDefinition("code_perf_bottleneck_red", "Performance & Dependency Bottleneck Hunter", "code_review", "Competitive", "Audits external SDKs/APIs and inefficient paths."),
            AgentDefinition("code_merge_resolver", "Merge & Integration Conflict Resolver", "code_review", "Collaborative", "Detects early integration and merge conflicts."),
            AgentDefinition("code_patch_formulator", "Refactoring & Patch Formulator", "code_review", "Collaborative", "Drafts concrete code cleanup and optimization patches."),
            AgentDefinition("code_quality_synthesizer", "Code Quality Synthesizer", "code_review", "Collaborative", "Consolidates review feedback into actionable PR suggestions."),
        ],
    ),
    CouncilDefinition(
        id="testing_security",
        name="Testing & Security Analysis Council",
        operating_mode="Competitive (Blue/Red)",
        purpose="Verify REQ-ID test traceability, deduplicate tests/alerts, and run SAST/SCA/Secrets/DAST.",
        agents=[
            AgentDefinition("testsec_local_orchestrator", "TestSec Local Orchestrator", "testing_security", "Local Overhead", "Coordinates asynchronous Blue vs Red security verification."),
            AgentDefinition("testsec_local_recorder", "TestSec Low-Level Session Recorder", "testing_security", "Local Overhead", "Logs scanner outputs and Blue/Red challenges."),
            AgentDefinition("testsec_coverage_blue", "Test Coverage & REQ-ID Traceability Engineer", "testing_security", "Blue Team", "Verifies every REQ-ID has linked tests and coverage proof."),
            AgentDefinition("testsec_alert_consolidator_blue", "Security Alert Consolidator & Explainer", "testing_security", "Blue Team", "Deduplicates noisy alerts and prioritizes critical issues."),
            AgentDefinition("testsec_duplicate_red", "Duplicate Test Detector", "testing_security", "Red Team", "Uses semantic similarity to flag redundant test cases."),
            AgentDefinition("testsec_sast_sca_red", "SAST, SCA & Secrets Challenger", "testing_security", "Red Team", "Orchestrates static analysis, dependency audit, and secrets scan."),
            AgentDefinition("testsec_dast_red", "DAST Runtime Exploiter", "testing_security", "Red Team", "Executes dynamic runtime security scans against staging."),
        ],
    ),
    CouncilDefinition(
        id="cicd_enforcement",
        name="CI/CD Enforcement Council",
        operating_mode="Rule-Based",
        purpose="Enforce deterministic test gates, flaky test detection, and pipeline policy compliance.",
        agents=[
            AgentDefinition("cicd_local_orchestrator", "CICD Local Orchestrator / Rule Engine", "cicd_enforcement", "Local Overhead", "Deterministic OPA/rule-based CI/CD gate controller."),
            AgentDefinition("cicd_local_recorder", "CICD Low-Level Session Recorder", "cicd_enforcement", "Local Overhead", "Logs pipeline policy evaluations and gate results."),
            AgentDefinition("cicd_flaky_enforcer", "Flaky Test & Determinism Enforcer", "cicd_enforcement", "Worker", "Detects timing races, shared state, and order dependencies."),
            AgentDefinition("cicd_sprawl_validator", "Coverage & Pipeline Sprawl Validator", "cicd_enforcement", "Worker", "Enforces coverage gates and flags copy-pasted CI scripts."),
        ],
    ),
    CouncilDefinition(
        id="release_readiness",
        name="Release Readiness Council",
        operating_mode="Structured Verification",
        purpose="Validate rollout/rollback plans, DB migrations, runbooks, resilience, and Go/No-Go status.",
        agents=[
            AgentDefinition("release_local_orchestrator", "Release Local Orchestrator", "release_readiness", "Local Overhead", "Coordinates structured pre-release verification."),
            AgentDefinition("release_local_recorder", "Release Low-Level Session Recorder", "release_readiness", "Local Overhead", "Logs release readiness checks and exceptions."),
            AgentDefinition("release_rollout_strategist", "Rollout & Rollback Strategist", "release_readiness", "Worker", "Splits large pushes into smaller reversible release steps."),
            AgentDefinition("release_schema_verifier", "Schema Migration & API Integration Verifier", "release_readiness", "Worker", "Validates backward-compatible DB migrations and APIs."),
            AgentDefinition("release_runbook_investigator", "Runbook & Observability Investigator", "release_readiness", "Worker", "Verifies recovery runbooks and observability correlation."),
            AgentDefinition("release_resilience_diag", "Scale, Resilience & Data Integrity Diagnostics Agent", "release_readiness", "Worker", "Analyzes cascading failure risks and data integrity."),
            AgentDefinition("release_gonogo_compiler", "Go/No-Go & Exception Compiler", "release_readiness", "Worker", "Generates formal Go/No-Go Report with waived checks."),
        ],
    ),
    CouncilDefinition(
        id="auditor",
        name="Auditor Council",
        operating_mode="Hybrid (Collab + Comp)",
        purpose="Detect gate bypasses, scope risk-based audits, assign owners, and compile evidence bundles.",
        agents=[
            AgentDefinition("audit_local_orchestrator", "Auditor Local Orchestrator", "auditor", "Local Overhead", "Coordinates audit scoping and evidence compilation."),
            AgentDefinition("audit_local_recorder", "Auditor Low-Level Session Recorder", "auditor", "Local Overhead", "Logs audit trails and compliance evidence checks."),
            AgentDefinition("audit_bypass_hunter", "Gate-Bypass & Permission Hunter", "auditor", "Competitive", "Detects manual deployments, bypassed gates, and excessive permissions."),
            AgentDefinition("audit_risk_scoper", "Risk-Based Scope Auditor", "auditor", "Competitive", "Scopes focused audit sessions on high-risk components."),
            AgentDefinition("audit_remediation_assigner", "Remediation Prioritizer & Owner Assigner", "auditor", "Collaborative", "Assigns severity ratings, owners, and timelines."),
            AgentDefinition("audit_evidence_compiler", "Traceable Evidence Bundle Compiler", "auditor", "Collaborative", "Compiles end-to-end compliance reports from 3D Blackboards."),
        ],
    ),
]


COUNCIL_MAP: Dict[str, CouncilDefinition] = {c.id: c for c in COUNCIL_DEFINITIONS}


def get_all_agents() -> List[AgentDefinition]:
    all_agents = list(SYSTEM_CORE_AGENTS)
    for council in COUNCIL_DEFINITIONS:
        all_agents.extend(council.agents)
    return all_agents


def verify_agent_headcount() -> int:
    total = len(get_all_agents())
    assert total == 49, f"Expected 49 agents, found {total}"
    return total
