"""Factory chọn chiến lược thông báo bên ngoài Service (tuân thủ OCP & DIP)."""

from __future__ import annotations

from collections.abc import Mapping

from src.domain.repair_job import InvalidInputError, NotificationChannel
from src.notification.strategy import NotificationStrategy


def _normalize_channel_key(channel: NotificationChannel | str | None) -> str:
    """Chuẩn hóa tên kênh; tài khoản cũ chưa chọn (None/rỗng) mặc định là in_app."""
    if channel is None or str(channel).strip() == "":
        return NotificationChannel.IN_APP.value
    if isinstance(channel, NotificationChannel):
        return channel.value
    return str(channel).strip().lower()


class NotificationStrategyFactory:
    """Đăng ký và tra cứu NotificationStrategy theo kênh nhận thông báo."""

    def __init__(
        self,
        strategies: Mapping[NotificationChannel | str, NotificationStrategy],
    ) -> None:
        self._strategies: dict[str, NotificationStrategy] = {
            _normalize_channel_key(key): strategy for key, strategy in strategies.items()
        }

    def register(
        self, channel: NotificationChannel | str, strategy: NotificationStrategy
    ) -> None:
        """Đăng ký thêm chiến lược cho kênh mới (ví dụ sms) mà không sửa AssignJobService."""
        self._strategies[_normalize_channel_key(channel)] = strategy

    def get_strategy(
        self, channel: NotificationChannel | str | None
    ) -> NotificationStrategy:
        """Trả về NotificationStrategy tương ứng; None/rỗng tự chọn in_app."""
        key = _normalize_channel_key(channel)
        strategy = self._strategies.get(key)
        if strategy is None:
            raise InvalidInputError(f"Kênh thông báo không được hỗ trợ: {channel}.")
        return strategy


def get_notification_strategy(
    channel: NotificationChannel | str | None,
    *,
    factory: NotificationStrategyFactory,
) -> NotificationStrategy:
    """Hàm tiện ích tra cứu chiến lược thông báo từ Factory."""
    return factory.get_strategy(channel)
