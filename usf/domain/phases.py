"""Workflow phase vocabulary (Slice 4).

Pure domain enum shared by the FSM engine and (later) the workflow service.
Values are the lowercase phase names used in ``transitions.yaml``.
"""

from __future__ import annotations

from enum import Enum


class Phase(str, Enum):
    """All workflow phases, grouped per the Foundation Release scope."""

    # ACTIVE — live in the Foundation Release (transitions.yaml: active_phases).
    INTAKE = "intake"
    ANALYSIS = "analysis"
    SPEC_DRAFT = "spec_draft"
    SPECIFICATION_APPROVAL = "specification_approval"

    # INACTIVE — defined but unreachable until later milestones.
    PLANNING = "planning"
    ARCHITECTURE = "architecture"
    PRODUCTION = "production"
    INTEGRATION_QC = "integration_qc"
    DOCUMENTATION_PACKAGING = "documentation_packaging"
    DELIVERY = "delivery"
    CUSTOMER_ACCEPTANCE = "customer_acceptance"
    PAYMENT_CLOSURE = "payment_closure"

    # EXCEPTION — reachable only via exception transitions, never active ones.
    PAUSED = "paused"
    AWAITING_CUSTOMER = "awaiting_customer"
    AWAITING_ADMINISTRATOR = "awaiting_administrator"
    REVISION_REQUESTED = "revision_requested"
    QC_FAILED = "qc_failed"
    ESCALATED = "escalated"
    CANCELLED = "cancelled"
    DISPUTED = "disputed"
    FAILED = "failed"
    COMPLETED = "completed"

    # Sentinel for exception entries with ``from: "*"`` — matches any live
    # phase in TransitionTable.find. Not a real workflow phase.
    ANY = "*"
