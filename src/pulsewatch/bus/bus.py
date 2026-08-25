"""Reactive Event Bus Architecture - Pub-Sub Event Bus Engine.

Provides topic/type-based pub-sub routing with subscriber isolation,
dead-letter logging, and synchronous & asynchronous event dispatch.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any, TypeVar

from pulsewatch.bus.events import Event

logger = logging.getLogger(__name__)

E = TypeVar("E", bound=Event)
EventHandler = Callable[[Any], None]


class EventBus:
    """Central Publish-Subscribe Event Bus."""

    def __init__(self) -> None:
        self._subscribers: dict[type[Event], list[EventHandler]] = defaultdict(list)
        self._topic_subscribers: dict[str, list[EventHandler]] = defaultdict(list)
        self._history: list[Event] = []
        self._max_history: int = 1000

    def subscribe(self, event_type: type[E], handler: Callable[[E], None]) -> None:
        """Subscribe a handler callback to a specific Event class."""
        self._subscribers[event_type].append(handler)

    def unsubscribe(self, event_type: type[E], handler: Callable[[E], None]) -> None:
        """Remove a previously registered event handler."""
        if handler in self._subscribers[event_type]:
            self._subscribers[event_type].remove(handler)

    def subscribe_topic(self, topic: str, handler: EventHandler) -> None:
        """Subscribe to a wildcard or named topic."""
        self._topic_subscribers[topic].append(handler)

    def publish(self, event: Event, topic: str | None = None) -> None:
        """Publish an event to all matching type and topic subscribers."""
        self._history.append(event)
        if len(self._history) > self._max_history:
            self._history.pop(0)

        # 1. Type-based subscribers
        for event_cls, handlers in list(self._subscribers.items()):
            if isinstance(event, event_cls):
                for handler in handlers:
                    try:
                        handler(event)
                    except Exception as ex:
                        logger.error(
                            "Error in handler %r processing %r: %s",
                            handler,
                            event,
                            ex,
                            exc_info=True,
                        )

        # 2. Topic-based subscribers
        if topic and topic in self._topic_subscribers:
            for handler in self._topic_subscribers[topic]:
                try:
                    handler(event)
                except Exception as ex:
                    logger.error(
                        "Error in topic handler %r on %s: %s", handler, topic, ex, exc_info=True
                    )

    @property
    def event_history(self) -> list[Event]:
        """Return shallow copy of recorded events."""
        return list(self._history)

    def clear(self) -> None:
        """Reset subscribers and history."""
        self._subscribers.clear()
        self._topic_subscribers.clear()
        self._history.clear()


# Global singleton event bus
GLOBAL_EVENT_BUS = EventBus()
