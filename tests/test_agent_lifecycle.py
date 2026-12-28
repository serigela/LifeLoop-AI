import asyncio
import unittest
from agents.insight_agent import InsightAgent
from core.message_bus import MessageBus
from core.orchestrator import Orchestrator


class AgentLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_insight_cancellation_releases_subscription(self):
        bus = MessageBus()
        agent = InsightAgent(bus)
        task = asyncio.create_task(agent.run())
        for _ in range(100):
            if bus.get_stats()["subscriber_counts"]:
                break
            await asyncio.sleep(0.001)
        self.assertEqual(bus.get_stats()["subscriber_counts"], {"*": 1})
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        self.assertFalse(agent.running)
        self.assertEqual(bus.get_stats()["subscriber_counts"], {})
        self.assertEqual(agent.get_recent_insights(0), [])

    async def test_repeated_one_shot_does_not_retain_queue(self):
        orchestrator = Orchestrator()
        for _ in range(2):
            result = await orchestrator.run_once()
            self.assertTrue(all(result["data_freshness"].values()))
            self.assertEqual(orchestrator.message_bus.get_stats()["subscriber_counts"], {})
