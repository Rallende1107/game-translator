import threading
from datetime import datetime
from enum import Enum
from typing import Callable, Optional


class LogLevel(Enum):
    INFO = "INFO"
    SUCCESS = "SUCCESS"
    WARNING = "WARNING"
    ERROR = "ERROR"
    DEBUG = "DEBUG"


LOG_COLORS = {
    LogLevel.INFO: "#4FC3F7",
    LogLevel.SUCCESS: "#81C784",
    LogLevel.WARNING: "#FFD54F",
    LogLevel.ERROR: "#EF5350",
    LogLevel.DEBUG: "#B0BEC5",
}


class LogEntry:
    def __init__(self, level: LogLevel, message: str):
        self.level = level
        self.message = message
        self.timestamp = datetime.now().strftime("%H:%M:%S")

    def __str__(self):
        return f"[{self.timestamp}] [{self.level.value}] {self.message}"


class AppLogger:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._callbacks: list[Callable] = []
                cls._instance._clear_callbacks: list[Callable] = []
                cls._instance._history: list[LogEntry] = []
        return cls._instance

    def subscribe(self, callback: Callable[[LogEntry], None]):
        self._callbacks.append(callback)

    def unsubscribe(self, callback: Callable[[LogEntry], None]):
        if callback in self._callbacks:
            self._callbacks.remove(callback)

    def subscribe_clear(self, callback: Callable[[], None]):
        self._clear_callbacks.append(callback)

    def unsubscribe_clear(self, callback: Callable[[], None]):
        if callback in self._clear_callbacks:
            self._clear_callbacks.remove(callback)

    def _emit(self, entry: LogEntry):
        self._history.append(entry)
        for cb in self._callbacks:
            try:
                cb(entry)
            except Exception:
                pass

    def clear(self):
        """Limpia el historial y notifica a todos los paneles de log."""
        self._history.clear()
        for cb in self._clear_callbacks:
            try:
                cb()
            except Exception:
                pass

    def info(self, message: str):
        self._emit(LogEntry(LogLevel.INFO, message))

    def success(self, message: str):
        self._emit(LogEntry(LogLevel.SUCCESS, message))

    def warning(self, message: str):
        self._emit(LogEntry(LogLevel.WARNING, message))

    def error(self, message: str):
        self._emit(LogEntry(LogLevel.ERROR, message))

    def debug(self, message: str):
        self._emit(LogEntry(LogLevel.DEBUG, message))

    def get_history(self) -> list[LogEntry]:
        return list(self._history)

    def clear_history(self):
        self._history.clear()


logger = AppLogger()
