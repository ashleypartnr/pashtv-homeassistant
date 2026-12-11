"""Text boxes."""

from homeassistant.components.text import TextEntity

from . import PashTVEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        PashTVText(entry.runtime_data, *args)
        for args in (
            ("red_bar-welcome_line", "Welcome line", "mdi:hand-wave"),
            ("red_bar-welcome_name", "Welcome name", "mdi:account-group"),
            ("top_bar-left_side_disney_text", "Disney text", "mdi:castle"),
            ("top_bar-left_side_polynesian_text", "Polynesian text", "mdi:palm-tree"),
            ("top_bar-right_side_text", "Top right text", "mdi:format-text"),
            ("background-url", "Background link", "mdi:image"),
        )
    )


class PashTVText(PashTVEntity, TextEntity):
    @property
    def native_value(self) -> str:
        return self.field_value[:255]

    async def async_set_value(self, value: str) -> None:
        await self.coordinator.async_save({self.field: value})
