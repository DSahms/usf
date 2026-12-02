"""Contract base class with explicit schema versions (Slice 7a).

Every typed artifact subclasses :class:`Contract`. Each subclass declares a
``CONTRACT_TYPE`` identifier and a ``SCHEMA_VERSION``. The module-level
registry enforces uniqueness of (type, version) pairs and requires an
explicit ``from_previous`` migration helper on every version bump.
"""

from __future__ import annotations

from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict

from usf.domain.errors import ContractDefinitionError as ContractDefinitionError

# Internal registry: CONTRACT_TYPE -> SCHEMA_VERSION -> Contract subclass.
# Per-process, module-level state. The base Contract itself is never stored.
_REGISTRY: dict[str, dict[str, type[Contract]]] = {}


class Contract(BaseModel):
    """Base class for all typed artifacts. Never instantiated directly."""

    SCHEMA_VERSION: ClassVar[str]
    CONTRACT_TYPE: ClassVar[str]

    # Marker for abstract intermediate bases (e.g. TraceableContract).
    # Subclasses that set ``_ABSTRACT = True`` skip the registry checks.
    # Concrete subclasses do not inherit the marker's effect: the check
    # reads ``cls.__dict__`` so a concrete subclass must still declare
    # its own SCHEMA_VERSION and CONTRACT_TYPE.
    _ABSTRACT: ClassVar[bool] = False

    model_config = ConfigDict(extra="forbid")

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        if cls.__dict__.get("_ABSTRACT", False):
            return
        if "SCHEMA_VERSION" not in cls.__dict__:
            raise ContractDefinitionError(
                f"{cls.__name__} must define SCHEMA_VERSION",
                context={"contract": cls.__name__},
            )
        if "CONTRACT_TYPE" not in cls.__dict__:
            raise ContractDefinitionError(
                f"{cls.__name__} must define CONTRACT_TYPE",
                context={"contract": cls.__name__},
            )
        versions = _REGISTRY.get(cls.CONTRACT_TYPE)
        if versions is None:
            _REGISTRY[cls.CONTRACT_TYPE] = {cls.SCHEMA_VERSION: cls}
            return
        if cls.SCHEMA_VERSION in versions:
            raise ContractDefinitionError(
                f"{cls.CONTRACT_TYPE} {cls.SCHEMA_VERSION} is already registered",
                context={
                    "contract_type": cls.CONTRACT_TYPE,
                    "schema_version": cls.SCHEMA_VERSION,
                },
            )
        if "from_previous" not in cls.__dict__:
            raise ContractDefinitionError(
                f"{cls.__name__} must override from_previous for schema migration",
                context={
                    "contract_type": cls.CONTRACT_TYPE,
                    "schema_version": cls.SCHEMA_VERSION,
                },
            )
        versions[cls.SCHEMA_VERSION] = cls

    @classmethod
    def from_previous(cls, prev: dict[str, Any]) -> Contract:
        """Migrate the previous schema version's payload dict to this version."""
        raise NotImplementedError(
            f"{cls.__name__} must override from_previous for schema migration"
        )
