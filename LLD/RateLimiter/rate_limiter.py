import time
from dataclasses import dataclass,field
from abc import ABC, abstractmethod
from typing import Dict, Tuple, List

class RateLimiterStrategy(ABC):
    @abstractmethod
    def allow_request(self, client_id: str) -> bool:
        pass

@dataclass
class FixedWindowStrategy(RateLimiterStrategy):
    max_requests: int
    window_secs: float
    _store: Dict[str, Tuple] = field(default_factory=dict)
    # client_id -> (window_start, count)

    def allow_request(self, client_id: str) -> bool:
        now = time.time()
        window_start, count = self._store.get(client_id, (now, 0))

        # Reset window if expired
        if now - window_start >= self.window_secs:
            window_start, count = now, 0

        if count < self.max_requests:
            self._store[client_id] = (window_start, count+1)
            return True

        return False


@dataclass
class TokenBucketStrategy(RateLimiterStrategy):
    capacity: int
    refill_rate: float # tokens per second
    _buckets: Dict[str, Tuple] = field(default_factory=dict)
    # client_id -> (tokens, last_refill_time)

    def allow_request(self, client_id: str) -> bool:
        now = time.time()
        tokens, last_refill = self._buckets.get(client_id, (float(self.capacity), now))

        # Refill
        elapsed = now - last_refill
        tokens = min(self.capacity, tokens + elapsed*self.refill_rate)

        if tokens >= 1:
            self._buckets[client_id] = (tokens-1, now)
            return True

        self._buckets[client_id] = (tokens, now)
        return False


class RateLimiter:
    def __init__(self, strategy: RateLimiterStrategy):
        self.strategy = strategy

    def set_strategy(self, strategy: RateLimiterStrategy):
        self.strategy = strategy

    def is_allowed(self, client_id: str) -> bool:
        return self.strategy.allow_request(client_id)



if __name__ == '__main__':
    limiter = RateLimiter(FixedWindowStrategy(max_requests=2, window_secs=5.0))
    for i in range(4):
        print(f"FixedWindow request_id: {i+1}. request allowed: {limiter.is_allowed('user_1')}")

    print()
    limiter.set_strategy(TokenBucketStrategy(capacity=3, refill_rate=1.0))
    for i in range(5):
        print(f"TokenBucket request_id: {i+1}. request allowed: {limiter.is_allowed('user_1')}")