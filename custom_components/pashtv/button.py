"""Go back to the normal home screen video."""

from homeassistant.components.button import ButtonEntity

from . import PashTVEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [PashTVButton(entry.runtime_data, "background-url", "Remove background", "mdi:image-remove")]
    )


class PashTVButton(PashTVEntity, ButtonEntity):
    async def async_press(self) -> None:
        await self.coordinator.async_save({"background-url": "", "background-until": ""})
