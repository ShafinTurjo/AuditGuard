from enum import StrEnum


class RoleName(StrEnum):
    ADMIN = "Admin"
    COMPLIANCE_OFFICER = "Compliance Officer"
    AUDITOR = "Auditor"
    FINANCE_STAFF = "Finance Staff"
    EXECUTIVE = "Executive"


ALL_ROLES = [r.value for r in RoleName]
ROLE_DESCRIPTIONS = {
    RoleName.ADMIN: "Manage users, data sources, rules, and policies",
    RoleName.COMPLIANCE_OFFICER: "Review findings, upload policies, adjust thresholds",
    RoleName.AUDITOR: "Read-only access to findings, evidence and audit trail",
    RoleName.FINANCE_STAFF: "See findings on own submissions and add a justification",
    RoleName.EXECUTIVE: "See dashboards and reports",
}

# Reusable role groups
A, CO, AUD, FS, EX = (RoleName.ADMIN, RoleName.COMPLIANCE_OFFICER, RoleName.AUDITOR,
                      RoleName.FINANCE_STAFF, RoleName.EXECUTIVE)
