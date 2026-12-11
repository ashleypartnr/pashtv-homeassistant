"""Countdown pickers."""

from datetime import datetime

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.util import dt as dt_util

from . import PashTVEntity

FORMAT = "%Y-%m-%d %H:%M:%S"  # local time, no timezone: what the TV expects


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        PashTVCountdown(entry.runtime_data, f"{group}-countdown_end_date_time", name, "mdi:timer-sand")
        for group, name in (
            ("countdown", "Countdown"),
            ("secondary_countdown", "Second countdown"),
        )
    )


class PashTVCountdown(PashTVEntity, DateTimeEntity):
    @property
    def native_value(self) -> datetime | None:
        try:
            value = datetime.strptime(self.field_value, FORMAT)
        except ValueError:
            return None
        return value.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)

    async def async_set_value(self, value: datetime) -> None:
        await self.coordinator.async_save(
            {self.field: dt_util.as_local(value).strftime(FORMAT)}
        )
