package com.ssafy.scope.auth;
import com.ssafy.scope.common.ApiException;
import org.junit.jupiter.api.Test;
import java.time.*;
import static org.junit.jupiter.api.Assertions.*;
class LoginThrottleTest {
 @Test void reservationsAreBoundedAndCooldownExpires(){var clock=new MutableClock();var throttle=new LoginThrottle(2,Duration.ofSeconds(10),4,clock);throttle.reserve("alice","ip");throttle.reserve("alice","ip");assertEquals(429,assertThrows(ApiException.class,()->throttle.reserve("alice","ip")).status);clock.now=clock.now.plusSeconds(10);assertDoesNotThrow(()->throttle.reserve("alice","ip"));}
 @Test void successClearsAccountCounterButNotIpSprayCounter(){var throttle=new LoginThrottle(1,Duration.ofHours(1),100,Clock.systemUTC());for(int i=0;i<20;i++){throttle.reserve("user"+i,"ip");throttle.success("user"+i);}assertThrows(ApiException.class,()->throttle.reserve("another","ip"));}
 @Test void capacityCannotEvictAnActiveThrottleToBypassLimit(){var throttle=new LoginThrottle(2,Duration.ofHours(1),2,Clock.systemUTC());throttle.reserve("one","ip");assertThrows(ApiException.class,()->throttle.reserve("two","ip"));}
 static class MutableClock extends Clock {Instant now=Instant.parse("2026-12-07T00:00:00Z");public ZoneId getZone(){return ZoneOffset.UTC;}public Clock withZone(ZoneId zone){return this;}public Instant instant(){return now;}}
}
