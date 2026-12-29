package org.example;

import java.util.HashMap;
import java.util.Map;

interface RateLimiterStrategy{
    boolean allowRequest(String clientId);
}

class FixedWindowStrategy implements RateLimiterStrategy{
    private static class WindowState{
        double windowStart;
        int count;
        WindowState(double windowStart, int count){
            this.windowStart = windowStart;
            this.count = count;
        }
    }

    private final int maxRequests;
    private final double windowSeconds;
    private final Map<String, WindowState> store = new HashMap<>();

    public FixedWindowStrategy(int maxRequests, double windowSeconds){
        this.maxRequests = maxRequests;
        this.windowSeconds = windowSeconds;
    }

    @Override
    public boolean allowRequest(String clientId) {
        double now = System.currentTimeMillis() / 1000.0;
        WindowState state = store.computeIfAbsent(clientId, k -> new WindowState(now, 0));

        // Reset window if expired
        if (now - state.windowStart >= this.windowSeconds){
            state.windowStart = now;
            state.count = 0;
        }

        if (state.count < maxRequests){
            state.count++;
            return true;
        }
        return false;
    }
}

class TokenBucketStrategy implements RateLimiterStrategy{
    private static class BucketState{
        double tokens;
        double lastRefillTime;

        BucketState(double tokens, double lastRefillTime){
            this.tokens = tokens;
            this.lastRefillTime = lastRefillTime;
        }
    }

    private final int capacity;
    private final double refillRate;
    private final Map<String, BucketState> buckets = new HashMap<>();

    public TokenBucketStrategy(int capacity, double refillRate){
        this.capacity = capacity;
        this.refillRate = refillRate;
    }

    @Override
    public boolean allowRequest(String clientId) {
        double now = System.currentTimeMillis() / 1000.0;
        BucketState state = buckets.computeIfAbsent(clientId, k -> new BucketState(capacity, now));

        //Refill token when expired
        double elapsed = now - state.lastRefillTime;
        state.tokens = Math.min(capacity, state.tokens + elapsed * refillRate);
        state.lastRefillTime = now;

        if (state.tokens >= 1){
            state.tokens -= 1;
            return true;
        }
        return false;
    }
}

class RateLimiter {
    private RateLimiterStrategy strategy;

    public RateLimiter(RateLimiterStrategy strategy){
        this.strategy = strategy;
    }

    public void setStrategy(RateLimiterStrategy strategy){
        this.strategy = strategy;
    }

    public boolean isAllowed(String clientId){
        return this.strategy.allowRequest(clientId);
    }
}

class RateLimiterDemo {
    public static void main(String []args){
        RateLimiter rateLimiter = new RateLimiter(new FixedWindowStrategy(2, 5));
        for (int i=0;i<5;i++){
            System.out.println("TokenBucket req:" + (i+1) + ":" + rateLimiter.isAllowed("user_1"));
        }

        rateLimiter.setStrategy(new TokenBucketStrategy(3, 1.0));
        for (int i=0;i<4;i++){
            System.out.println("TokenBucket req:" + (i+1) + ":" + rateLimiter.isAllowed("user_1"));
        }
    }
}