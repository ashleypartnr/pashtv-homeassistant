"""Edit the Pash TV dashboard from Home Assistant."""

from datetime import timedelta
import logging

from aiohttp import ClientError, ClientTimeout

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

DOMAIN = "pashtv"
PLATFORMS = [Platform.DATETIME, Platform.TEXT, Platform.TODO]
TIMEOUT = ClientTimeout(total=15)


class InvalidAuth(HomeAssistantError):
    """The password was rejected."""


async def async_save(hass: HomeAssistant, config: dict, fields: dict[str, str]) -> None:
    """Change the given fields. With none, this just checks the password."""
    data = {"password": config[CONF_PASSWORD], "save": "1", **fields}
    try:
        async with async_get_clientsession(hass).post(
            config[CONF_URL] + "/", data=data, allow_redirects=False, timeout=TIMEOUT
        ) as resp:
            if resp.status == 302 and "saved" in resp.headers.get("Location", ""):
                return
            text = await resp.text()
    except (ClientError, TimeoutError) as err:
        raise HomeAssistantError(f"Couldn't reach Pash TV: {err}") from err
    if "Wrong password" in text:
        raise InvalidAuth("Pash TV password is wrong")
    raise HomeAssistantError(f"Pash TV couldn't save (HTTP {resp.status})")


class PashTVCoordinator(DataUpdateCoordinator[dict]):
    """Reads options.json once a minute."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            logging.getLogger(__name__),
            config_entry=entry,
            name="Pash TV",
            update_interval=timedelta(minutes=1),
        )

    async def _async_update_data(self) -> dict:
        try:
            async with async_get_clientsession(self.hass).get(
                self.config_entry.data[CONF_URL] + "/options.json", timeout=TIMEOUT
            ) as resp:
                resp.raise_for_status()
                return await resp.json()
        except (ClientError, TimeoutError, ValueError) as err:
            raise UpdateFailed(f"Couldn't read Pash TV: {err}") from err

    async def async_save(self, fields: dict[str, str]) -> None:
        await async_save(self.hass, self.config_entry.data, fields)
        await self.async_refresh()


class PashTVEntity(CoordinatorEntity[PashTVCoordinator]):
    """Base for all Pash TV entities. Fields are named "group-key"."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: PashTVCoordinator, field: str, name: str, icon: str
    ) -> None:
        super().__init__(coordinator)
        self.field = field
        self._attr_name = name
        self._attr_icon = icon
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}-{field}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Pash TV",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=entry.data[CONF_URL],
        )

    @property
    def field_value(self) -> str:
        group, key = self.field.split("-")
        return (self.coordinator.data.get(group) or {}).get(key) or ""


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    entry.runtime_data = coordinator = PashTVCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
