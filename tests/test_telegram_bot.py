import unittest
from unittest.mock import AsyncMock, Mock
from telegram.error import TimedOut
from telegram_bot import LiveNotificationBot, LiveStream, TelegramNotifier, YouTubeLiveMonitor


class NotificationTests(unittest.IsolatedAsyncioTestCase):
    def stream(self):
        return LiveStream("video-1", "<방송>", "채널", "", "https://www.youtube.com/watch?v=video-1",
                          started_at="2026-10-31T00:00:00Z")

    def notifier(self):
        notifier = object.__new__(TelegramNotifier)
        notifier.chat_id = "local-test"
        notifier.bot = Mock(send_message=AsyncMock())
        return notifier

    async def test_send_waits_for_telegram_and_reports_failure(self):
        notifier = self.notifier()
        self.assertTrue(await notifier.send_live_notification(self.stream()))
        notifier.bot.send_message.assert_awaited_once()
        notifier.bot.send_message.side_effect = TimedOut()
        self.assertFalse(await notifier.send_live_notification(self.stream()))
        self.assertEqual(notifier.bot.send_message.await_count, 2)

    async def test_failed_delivery_is_retried_until_success(self):
        bot = object.__new__(LiveNotificationBot)
        bot.monitor = YouTubeLiveMonitor("local-test", [])
        bot.monitor.get_live_streams = Mock(return_value=[self.stream()])
        bot.notifier = Mock(send_live_notification=AsyncMock(side_effect=[False, True]))
        await bot.run_once()
        self.assertNotIn("video-1", bot.monitor.notified_streams)
        await bot.run_once()
        self.assertIn("video-1", bot.monitor.notified_streams)
        await bot.run_once()
        self.assertEqual(bot.notifier.send_live_notification.await_count, 2)

    async def test_temporary_empty_poll_does_not_repeat_successful_delivery(self):
        bot = object.__new__(LiveNotificationBot)
        bot.monitor = YouTubeLiveMonitor("local-test", [])
        bot.monitor.get_live_streams = Mock(side_effect=[[self.stream()], [], [self.stream()]])
        bot.notifier = Mock(send_live_notification=AsyncMock(return_value=True))
        for _ in range(3):
            await bot.run_once()
        bot.notifier.send_live_notification.assert_awaited_once()

    async def test_message_is_escaped_and_uses_kst_independent_of_host(self):
        message = self.notifier()._format_message(self.stream())
        self.assertIn("&lt;방송&gt;", message)
        self.assertIn("2026-10-31 09:00:00 KST", message)


if __name__ == "__main__":
    unittest.main()
