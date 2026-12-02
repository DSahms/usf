"""Registry seeding from JSON documents (Slice 9, Ruling 13, stdlib only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from usf.domain.errors import ConfigNotFound
from usf.services.agents import AgentConfig, create_agent, edit_agent, get_agent
from usf.services.cells import CellConfig, create_cell, edit_cell, get_cell


def load_seed_file(path: Path) -> dict[str, Any]:
    """Load a seed document from a UTF-8 JSON file."""
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def seed_registry(session: Session, document: dict[str, Any], actor: str) -> list[str]:
    """Apply a seed doc, agents then cells in order. One entry per new version."""
    created: list[str] = []
    for item in document.get("agents", []):
        agent_name: str = item["name"]
        agent_config = AgentConfig.model_validate(item["config"])
        try:
            latest_agent = get_agent(session, agent_name)
        except ConfigNotFound:
            agent_view = create_agent(session, agent_name, agent_config, actor)
            created.append(f"agent:{agent_name}@v{agent_view.version}")
            continue
        if latest_agent.config != agent_config:
            agent_view = edit_agent(session, agent_name, agent_config, actor)
            created.append(f"agent:{agent_name}@v{agent_view.version}")
    for item in document.get("cells", []):
        cell_name: str = item["name"]
        cell_config = CellConfig.model_validate(item["config"])
        try:
            latest_cell = get_cell(session, cell_name)
        except ConfigNotFound:
            cell_view = create_cell(session, cell_name, cell_config, actor)
            created.append(f"cell:{cell_name}@v{cell_view.version}")
            continue
        if latest_cell.config != cell_config:
            cell_view = edit_cell(session, cell_name, cell_config, actor)
            created.append(f"cell:{cell_name}@v{cell_view.version}")
    return created
