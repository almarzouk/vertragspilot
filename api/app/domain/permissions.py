"""Who may do what. The API checks every rule here; the frontend only hides buttons.

Roles: legal (Rechtsabteilung), owner (Vertragsverantwortliche), approver (Freigeber), management
(Geschäftsführung), admin (Administration). Contract-level visibility is in app.modules.contracts.access.
"""

ROLES = ("legal", "owner", "approver", "management", "admin")

SEE_ALL_CONTRACTS = {"legal", "management", "admin"}
EDIT_ANY_CONTRACT = {"legal", "admin"}
CREATE_CONTRACT = {"legal", "owner", "admin"}
MANAGE_TEMPLATES = {"legal", "admin"}
MANAGE_RISK_RULES = {"legal"}
MANAGE_SETTINGS = {"admin"}
SEE_REPORTS = {"legal", "management", "admin"}
SEE_AUDIT = {"admin", "legal"}
MANAGE_COUNTERPARTIES = {"legal", "owner", "admin"}


def can(role: str, group: set[str]) -> bool:
    return role in group
