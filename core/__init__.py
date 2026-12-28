"""Core orchestration modules for LifeLoop AI."""
from core.message_bus import MessageBus, Event

__all__ = ["MessageBus", "Event", "Orchestrator"]


def __getattr__(name):
    # Importing a low-level message bus must not initialize the higher-level agents.
    if name == "Orchestrator":
        from core.orchestrator import Orchestrator
        return Orchestrator
    raise AttributeError(name)
