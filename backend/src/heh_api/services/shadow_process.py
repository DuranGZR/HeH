"""One isolated, prewarmed worker; no queue of user queries and no uncancelled inference."""

import json
import subprocess
import sys
from contextlib import suppress
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Lock, Thread
from time import monotonic

import psutil

from heh_api.domain.search_intent import InputSourceKind
from heh_api.services.model_registry import D50_FP32
from heh_api.services.shadow_worker import ShadowComparison

SHADOW_TIMEOUT_SECONDS = 0.120


class ShadowFailure(RuntimeError):
    pass


class ShadowProcess:
    def __init__(self, bundle: Path) -> None:
        self._bundle = bundle
        self._process: subprocess.Popen[str] | None = None
        self._messages: Queue[str | None] = Queue(maxsize=1)
        self._lock = Lock()
        self._closed = False

    def _offer(self, message: str | None) -> None:
        with suppress(Full):
            self._messages.put_nowait(message)

    def _read(self, process: subprocess.Popen[str]) -> None:
        if process.stdout is None:
            self._offer(None)
            return
        try:
            while line := process.stdout.readline(4097):
                self._offer(line)
        finally:
            process.stdout.close()
            self._offer(None)

    def start(self) -> bool:
        if self._closed:
            return False
        if self._process is not None:
            return True
        try:
            self._process = subprocess.Popen(  # noqa: S603 -- fixed interpreter/module, no shell
                [sys.executable, "-m", "heh_api.services.shadow_worker", str(self._bundle)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                bufsize=1,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            Thread(target=self._read, args=(self._process,), daemon=True).start()
            if json.loads(self._messages.get(timeout=10) or "null") == {"ready": True}:
                return True
        except (OSError, ValueError, Empty):
            pass
        self.close()
        return False

    def compare(self, query: str, input_source: InputSourceKind) -> ShadowComparison:
        if not self._lock.acquire(blocking=False):
            raise ShadowFailure("busy")
        try:
            process = self._process
            if self._closed or process is None or process.poll() is not None:
                raise ShadowFailure("unavailable")
            if process.stdin is None:
                raise ShadowFailure("unavailable")
            deadline = monotonic() + SHADOW_TIMEOUT_SECONDS
            process.stdin.write(
                json.dumps({"query": query, "input_source": input_source}, ensure_ascii=False)
                + "\n"
            )
            process.stdin.flush()
            line = self._messages.get(timeout=max(0, deadline - monotonic()))
            if line is None:
                raise ShadowFailure("unavailable")
            comparison = ShadowComparison.model_validate_json(line)
            if comparison.model_version != D50_FP32.version:
                raise ValueError("Unapproved worker identity")
            if monotonic() > deadline:
                raise Empty
            return comparison
        except Empty:
            self.close()
            raise ShadowFailure("timeout") from None
        except (OSError, ValueError):
            self.close()
            raise ShadowFailure("error") from None
        finally:
            self._lock.release()

    def close(self) -> None:
        self._closed = True
        process = self._process
        if process is not None and process.poll() is None:
            # Windows venv launchers can own the actual Python worker as a child.
            with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
                for child in reversed(psutil.Process(process.pid).children(recursive=True)):
                    with suppress(psutil.NoSuchProcess):
                        child.kill()
            with suppress(OSError):
                process.kill()
        self._offer(None)
        if process is not None:
            Thread(target=self._reap, args=(process,), daemon=True).start()
            self._process = None

    @staticmethod
    def _reap(process: subprocess.Popen[str]) -> None:
        process.wait()
        if process.stdin is not None:
            with suppress(OSError, ValueError):
                process.stdin.close()
