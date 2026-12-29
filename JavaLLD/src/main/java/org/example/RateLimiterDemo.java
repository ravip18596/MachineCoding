package org.example;

import java.util.HashMap;
import java.util.Map;

// 1. Strategy Interface
interface RateLimiterStrategy {
    boolean allowRequest(String clientId);
}

// 2. Concrete Strategy A: Fixed Window Counter
class FixedWindowStrategy implements RateLimiterStrategy {
    private static class WindowState {
        double windowStart;
        int count;

        WindowState(double windowStart, int count) {
            this.windowStart = windowStart;
            this.count = count;
        }
    }

    private final int maxRequests;
    private final double windowSeconds;
    private final Map<String, WindowState> store = new HashMap<>();

    public FixedWindowStrategy(int maxRequests, double windowSeconds) {
        this.maxRequests = maxRequests;
        this.windowSeconds = windowSeconds;
    }

    @Override
    public boolean allowRequest(String clientId) {
        double now = System.currentTimeMillis() / 1000.0;
        WindowState state = store.computeIfAbsent(clientId, k -> new WindowState(now, 0));

        // Reset window if expired
        if (now - state.windowStart >= windowSeconds) {
            state.windowStart = now;
            state.count = 0;
        }

        if (state.count < maxRequests) {
            state.count++;
            return true;
        }
        return false;
    }
}

// 3. Concrete Strategy B: Token Bucket
class TokenBucketStrategy implements RateLimiterStrategy {
    private static class BucketState {
        double tokens;
        double lastRefillTime;

        BucketState(double tokens, double lastRefillTime) {
            this.tokens = tokens;
            this.lastRefillTime = lastRefillTime;
        }
    }

    private final int capacity;
    private final double refillRate; // tokens per second
    private final Map<String, BucketState> buckets = new HashMap<>();

    public TokenBucketStrategy(int capacity, double refillRate) {
        this.capacity = capacity;
        this.refillRate = refillRate;
    }

    @Override
    public boolean allowRequest(String clientId) {
        double now = System.currentTimeMillis() / 1000.0;
        BucketState state = buckets.computeIfAbsent(clientId, k -> new BucketState(capacity, now));

        // Refill tokens based on elapsed time
        double elapsed = now - state.lastRefillTime;
        state.tokens = Math.min(capacity, state.tokens + elapsed * refillRate);
        state.lastRefillTime = now;

        if (state.tokens >= 1.0) {
            state.tokens -= 1.0;
            return true;
        }
        return false;
    }
}

// 4. Context Class
class RateLimiter {
    private RateLimiterStrategy strategy;

    public RateLimiter(RateLimiterStrategy strategy) {
        this.strategy = strategy;
    }

    public void setStrategy(RateLimiterStrategy strategy) {
        this.strategy = strategy;
    }

    public boolean isAllowed(String clientId) {
        return strategy.allowRequest(clientId);
    }
}

public class RateLimiterDemo {
    public static void main(String[] args) {
        RateLimiter limiter = new RateLimiter(new TokenBucketStrategy(3, 1.0));
        for (int i = 0; i < 5; i++) {
            System.out.println("TokenBucket req " + (i + 1) + ": " + limiter.isAllowed("user_1"));
        }

        // Swap strategy at runtime
        limiter.setStrategy(new FixedWindowStrategy(2, 5.0));
        for (int i = 0; i < 4; i++) {
            System.out.println("FixedWindow req " + (i + 1) + ": " + limiter.isAllowed("user_1"));
        }
    }
}