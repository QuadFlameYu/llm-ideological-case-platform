import time
from collections import defaultdict
from datetime import date
from typing import Any

from app.core.errors import ApiError


class RateLimiter:
    def __init__(self) -> None:
        self._minute_hits: dict[tuple[str, str], list[float]] = defaultdict(list)
        self._day_hits: dict[tuple[str, str], list[Any]] = {}
        self._active_streams: set[str] = set()

    def check(self, user_id: str, bucket: str, per_minute: int | None = None, per_day: int | None = None) -> None:
        now = time.monotonic()
        key = (bucket, str(user_id))
        if per_minute is not None:
            hits = [hit for hit in self._minute_hits[key] if now - hit < 60]
            self._minute_hits[key] = hits
            if len(hits) >= per_minute:
                raise ApiError(7001, "请求过于频繁，请稍后再试", 429)
        today = date.today().isoformat()
        if per_day is not None:
            record = self._day_hits.get(key)
            if record is None or record[0] != today:
                record = [today, 0]
            if record[1] >= per_day:
                self._day_hits[key] = record
                raise ApiError(7001, "今日次数已用完，请次日再试", 429)
        if per_minute is not None:
            self._minute_hits[key].append(now)
        if per_day is not None:
            record = self._day_hits.get(key)
            if record is None or record[0] != today:
                record = [today, 0]
            record[1] += 1
            self._day_hits[key] = record

    def acquire_stream(self, user_id: str) -> None:
        key = str(user_id)
        if key in self._active_streams:
            raise ApiError(7001, "当前已有生成任务进行中，请稍候", 429)
        self._active_streams.add(key)

    def release_stream(self, user_id: str) -> None:
        self._active_streams.discard(str(user_id))


rate_limiter = RateLimiter()
