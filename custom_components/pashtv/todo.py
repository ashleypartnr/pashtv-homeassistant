"""Playlists, as a to-do list: one Apple Music link per item."""

from urllib.parse import urlparse

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.exceptions import ServiceValidationError

from . import PashTVEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [PashTVPlaylists(entry.runtime_data, "playlists", "Playlists", "mdi:playlist-music")]
    )


class PashTVPlaylists(PashTVEntity, TodoListEntity):
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.MOVE_TODO_ITEM
    )

    @property
    def _urls(self) -> list[str]:
        return [p["playlist_url"] for p in self.coordinator.data.get("playlists", [])]

    @property
    def todo_items(self) -> list[TodoItem]:
        return [
            TodoItem(uid=url, summary=url, status=TodoItemStatus.NEEDS_ACTION)
            for url in self._urls
        ]

    async def _save(self, urls: list[str]) -> None:
        await self.coordinator.async_save({"playlists": "\n".join(urls)})

    def _check(self, url: str | None) -> str:
        # Drop any "?l=..." sharing suffix; the TV needs the last part to be pl.xxx
        url = (url or "").strip().split("?")[0].rstrip("/")
        parsed = urlparse(url)
        if (
            parsed.hostname != "music.apple.com"
            or not parsed.path.rsplit("/", 1)[-1].startswith("pl.")
            or len(url.split()) != 1
        ):
            raise ServiceValidationError("That isn't an Apple Music playlist link")
        return url

    async def async_create_todo_item(self, item: TodoItem) -> None:
        url = self._check(item.summary)
        if url in self._urls:
            raise ServiceValidationError("That playlist is already on the list")
        await self._save([*self._urls, url])

    async def async_update_todo_item(self, item: TodoItem) -> None:
        if not item.summary or item.summary == item.uid:
            # Only ticked or unticked, which means nothing here.
            self.async_write_ha_state()
            return
        new = self._check(item.summary)
        if new != item.uid and new in self._urls:
            raise ServiceValidationError("That playlist is already on the list")
        await self._save([new if url == item.uid else url for url in self._urls])

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        await self._save([url for url in self._urls if url not in uids])

    async def async_move_todo_item(self, uid: str, previous_uid: str | None = None) -> None:
        urls = [url for url in self._urls if url != uid]
        urls.insert(urls.index(previous_uid) + 1 if previous_uid in urls else 0, uid)
        await self._save(urls)
