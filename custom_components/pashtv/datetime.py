"""Countdown pickers."""

from datetime import datetime

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.util import dt as dt_util

from . import UNTIL_FORMAT as FORMAT, PashTVEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        PashTVCountdown(entry.runtime_data, *args)
        for args in (
            ("countdown-countdown_end_date_time", "Countdown", "mdi:timer-sand"),
            ("secondary_countdown-countdown_end_date_time", "Second countdown", "mdi:timer-sand"),
            ("background-until", "Background until", "mdi:image-sync"),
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
