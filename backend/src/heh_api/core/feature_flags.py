"""D53 server-owned switch; disabling immediately retires the shadow process."""

from collections.abc import Callable
from threading import Event
from typing import Literal


class NLPFeatureFlags:
    def __init__(self, *, shadow_enabled: bool, stop_shadow: Callable[[], None]) -> None:
        self._enabled = Event()
        self._stop = stop_shadow
        if shadow_enabled:
            self._enabled.set()

    @property
    def shadow_enabled(self) -> bool:
        return self._enabled.is_set()

    @property
    def mode(self) -> Literal["rules", "shadow"]:
        return "shadow" if self.shadow_enabled else "rules"

    def disable(self) -> None:
        self._enabled.clear()
        self._stop()
