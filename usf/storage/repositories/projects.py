"""Repository for Project rows. Caller owns transactions (CONVENTIONS.md)."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from usf.storage.models import Project


def create(session: Session, name: str, phase: str) -> Project:
    """Insert a Project row and return it (flush only; caller commits)."""
    project = Project(name=name, phase=phase)
    session.add(project)
    session.flush()
    return project


def get(session: Session, project_id: uuid.UUID) -> Project | None:
    """Return the Project with the given id, or None when missing."""
    return session.get(Project, project_id)
