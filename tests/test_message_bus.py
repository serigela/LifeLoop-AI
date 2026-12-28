import asyncio
import unittest

from core.message_bus import Event, MessageBus


class MessageBusTests(unittest.IsolatedAsyncioTestCase):
    async def test_fanout_and_drop_accounting(self):
        bus = MessageBus(max_queue_size=1, publish_timeout=0.25)
        slow = bus.subscribe("test")
        fast = bus.subscribe("*")
        slow.put_nowait(Event("old", "sample", {}))
        event = Event("test", "sample", {"value": 1})
        pending = asyncio.create_task(bus.publish(event))
        self.assertIs(await asyncio.wait_for(fast.get(), timeout=0.15), event)
        await pending
        self.assertEqual(bus.get_stats()["delivered"], 1)
        self.assertEqual(bus.get_stats()["dropped"], 1)

    async def test_wildcard_dedup_and_unsubscribe(self):
        bus = MessageBus()
        queue = bus.subscribe("*")
        await bus.publish(Event("*", "sample", {}))
        self.assertEqual(queue.qsize(), 1)
        bus.unsubscribe("*", queue)
        await bus.publish(Event("*", "sample", {}))
        self.assertEqual(queue.qsize(), 1)
        self.assertEqual(bus.get_stats()["subscriber_counts"], {})
