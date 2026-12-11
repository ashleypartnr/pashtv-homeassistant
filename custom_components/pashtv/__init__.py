"""Edit the Pash TV dashboard from Home Assistant."""

from datetime import timedelta
import logging
from pathlib import Path

import voluptuous as vol

from aiohttp import ClientError, ClientTimeout, FormData

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_URL, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.util import dt as dt_util
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

DOMAIN = "pashtv"
PLATFORMS = [
    Platform.BUTTON,
    Platform.DATETIME,
    Platform.SWITCH,
    Platform.TEXT,
    Platform.TODO,
]
TIMEOUT = ClientTimeout(total=15)
UPLOAD_TIMEOUT = ClientTimeout(total=900)
UNTIL_FORMAT = "%Y-%m-%d %H:%M:%S"  # local time, no timezone: what the TV expects
MEDIA_TYPES = {".jpg", ".jpeg", ".png", ".heic", ".mp4", ".m4v", ".mov"}

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
SET_BACKGROUND_SCHEMA = vol.Schema(
    {
        vol.Optional("media"): vol.Any(dict, None),
        vol.Optional("url"): vol.Any(cv.url, None),
        vol.Optional("until"): vol.Any(cv.datetime, None),
    }
)


class InvalidAuth(HomeAssistantError):
    """The password was rejected."""


async def async_save(
    hass: HomeAssistant, config: dict, fields: dict[str, str], file: Path | None = None
) -> None:
    """Change the given fields, and upload a background file if given.

    With no fields, this just checks the password."""
    data = FormData({"password": config[CONF_PASSWORD], "save": "1", **fields})
    handle = None
    if file:
        handle = await hass.async_add_executor_job(file.open, "rb")
        data.add_field("background_file", handle, filename=file.name)
    try:
        async with async_get_clientsession(hass).post(
            config[CONF_URL] + "/",
            data=data,
            allow_redirects=False,
            timeout=UPLOAD_TIMEOUT if file else TIMEOUT,
        ) as resp:
            if resp.status == 302 and "saved" in resp.headers.get("Location", ""):
                return
            text = await resp.text()
    except (ClientError, TimeoutError) as err:
        raise HomeAssistantError(f"Couldn't reach Pash TV: {err}") from err
    finally:
        if handle:
            await hass.async_add_executor_job(handle.close)
    if "Wrong password" in text:
        raise InvalidAuth("Pash TV password is wrong")
    if "<strong>" in text:  # the page's own error, e.g. a file that's too big
        reason = text.split("<strong>", 1)[1].split("</strong>", 1)[0]
        raise HomeAssistantError(f"Pash TV couldn't save: {reason}")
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

    async def async_save(self, fields: dict[str, str], file: Path | None = None) -> None:
        await async_save(self.hass, self.config_entry.data, fields, file)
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


def media_path(hass: HomeAssistant, media_id: str) -> Path:
    """Turn a picked Media item into a file path, e.g.
    media-source://media_source/local/xmas.mp4 -> /media/xmas.mp4"""
    prefix = "media-source://media_source/"
    if not media_id.startswith(prefix):
        raise ServiceValidationError("Pick a file from My media")
    folder, _, rel = media_id[len(prefix) :].partition("/")
    base = hass.config.media_dirs.get(folder)
    if base is None:
        raise ServiceValidationError(f"Unknown media folder: {folder}")
    path = (Path(base) / rel).resolve()
    if not path.is_relative_to(Path(base).resolve()):
        raise ServiceValidationError("That file is outside the media folder")
    if path.suffix.lower() not in MEDIA_TYPES:
        raise ServiceValidationError("Use a JPG, PNG, HEIC, MP4, M4V or MOV file")
    return path


async def async_set_background(call: ServiceCall) -> None:
    """Show a photo or video on the TV's home screen, optionally until a time."""
    hass = call.hass
    entries = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.state is ConfigEntryState.LOADED
    ]
    if not entries:
        raise ServiceValidationError("Pash TV isn't set up")
    media = (call.data.get("media") or {}).get("media_content_id")
    url = call.data.get("url")
    if bool(media) == bool(url):
        raise ServiceValidationError("Pick a media file or give a link (not both)")

    until = call.data.get("until")
    fields = {
        "background-until": dt_util.as_local(until).strftime(UNTIL_FORMAT)
        if until
        else ""
    }
    file = None
    if media:
        file = media_path(hass, media)
        if not await hass.async_add_executor_job(file.is_file):
            raise ServiceValidationError(f"File not found: {file.name}")
    else:
        fields["background-url"] = url
    await entries[0].runtime_data.async_save(fields, file)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    hass.services.async_register(
        DOMAIN, "set_background", async_set_background, schema=SET_BACKGROUND_SCHEMA
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    entry.runtime_data = coordinator = PashTVCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
