"""
Message Bus for inter-agent communication using asyncio queues.
Allows agents to publish events and subscribe to specific event types.
"""
import asyncio
import logging
from typing import Dict, List, Any
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class Event:
    """Event structure for message passing between agents."""
    event_type: str
    source_agent: str
    data: Dict[str, Any]
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


class MessageBus:
    """
    Asynchronous message bus for agent communication.
    Supports publish-subscribe pattern with event filtering.
    """

    def __init__(self, max_queue_size: int = 1000, publish_timeout: float = 5.0):
        if max_queue_size < 1 or publish_timeout <= 0:
            raise ValueError("queue size and publish timeout must be positive")
        self.publish_timeout = publish_timeout
        self.delivered = 0
        self.dropped = 0
        self.subscribers: Dict[str, List[asyncio.Queue]] = {}
        self.max_queue_size = max_queue_size
        logger.info("MessageBus initialized")

    def subscribe(self, event_type: str) -> asyncio.Queue:
        """
        Subscribe to a specific event type.
        Returns a queue that will receive matching events.
        """
        queue = asyncio.Queue(maxsize=self.max_queue_size)

        if event_type not in self.subscribers:
            self.subscribers[event_type] = []

        self.subscribers[event_type].append(queue)
        logger.info(f"New subscription to event_type: {event_type}")
        return queue

    async def publish(self, event: Event):
        """
        Publish an event to all subscribers of that event type.
        Also publishes to wildcard '*' subscribers.
        """
        logger.info(f"Publishing event: {event.event_type} from {event.source_agent}")

        targets = list(dict.fromkeys(
            self.subscribers.get(event.event_type, []) + self.subscribers.get("*", [])
        ))

        async def deliver(queue):
            try:
                await asyncio.wait_for(queue.put(event), timeout=self.publish_timeout)
                self.delivered += 1
            except asyncio.TimeoutError:
                self.dropped += 1
                logger.warning("Queue full, dropping event: %s", event.event_type)

        await asyncio.gather(*(deliver(queue) for queue in targets))

    def unsubscribe(self, event_type: str, queue: asyncio.Queue) -> None:
        """Remove a subscription without affecting other consumers."""
        queues = self.subscribers.get(event_type, [])
        if queue in queues:
            queues.remove(queue)
            if not queues:
                del self.subscribers[event_type]

    def get_stats(self) -> Dict[str, Any]:
        """Return current message bus statistics."""
        return {
            "event_types": list(self.subscribers.keys()),
            "delivered": self.delivered,
            "dropped": self.dropped,
            "subscriber_counts": {
                event_type: len(queues)
                for event_type, queues in self.subscribers.items()
            }
        }
