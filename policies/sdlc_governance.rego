package sdlc.governance

import future.keywords.if

default allow_release := false
default allow_blackboard_commit := false

# Release gate requires 100% REQ-ID test traceability, zero unwaived critical findings,
# passing CI/CD determinism, and explicit human approval.
allow_release if {
    input.req_traceability_pct == 100
    input.critical_unresolved_findings == 0
    input.scanner_failed == false
    input.cicd_passed == true
    input.human_approved == true
}

# Validated Write Protocol: only Central Memory Maintenance Agent can commit,
# and only after High-Level Orchestrator validation.
allow_blackboard_commit if {
    input.actor_agent == "Central Memory Maintenance & Update Agent"
    input.orchestrator_validated == true
    input.reason != ""
}

# Deny OSS GPL licenses in proprietary projects
deny[msg] if {
    input.project_license == "proprietary"
    some lic in input.detected_licenses
    startswith(upper(lic), "GPL")
    msg := sprintf("Restrictive OSS license detected in proprietary project: %v", [lic])
}

# Never treat scanner failure as a clean pass
deny[msg] if {
    input.scanner_failed == true
    msg := "Security scanner execution failed; cannot mark compliance gate as clean."
}
