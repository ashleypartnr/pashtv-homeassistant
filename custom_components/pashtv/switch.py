"""Christmas mode."""

from homeassistant.components.switch import SwitchEntity

from . import PashTVEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [PashTVSwitch(entry.runtime_data, "christmas-enabled", "Christmas mode", "mdi:snowflake")]
    )


class PashTVSwitch(PashTVEntity, SwitchEntity):
    @property
    def is_on(self) -> bool:
        return self.field_value == "1"

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_save({self.field: "1"})

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_save({self.field: "0"})
