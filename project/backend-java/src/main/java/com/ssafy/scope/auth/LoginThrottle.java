package com.ssafy.scope.auth;
import com.ssafy.scope.common.ApiException;
import org.springframework.stereotype.Component;
import org.springframework.beans.factory.annotation.Value;
import java.time.*;
import java.util.*;
import java.security.*;
import java.nio.charset.StandardCharsets;
@Component
public class LoginThrottle {
 private record Bucket(Instant until,int count){}
 private final Map<String,Bucket> buckets=new HashMap<>();
 private final int limit,maxKeys;private final Duration window;private final Clock clock;
 @org.springframework.beans.factory.annotation.Autowired
 public LoginThrottle(@Value("${app.security.login-attempts:5}")int limit,@Value("${app.security.login-window-seconds:900}")int seconds){this(limit,Duration.ofSeconds(seconds),10000,Clock.systemUTC());}
 LoginThrottle(int limit,Duration window,int maxKeys,Clock clock){if(limit<1||window.isNegative()||window.isZero())throw new IllegalArgumentException();this.limit=limit;this.window=window;this.maxKeys=maxKeys;this.clock=clock;}
 public void reserve(String login,String ip){reserveKeys(List.of(key("account:"+login),key("ip:"+ip)));}
 private synchronized void reserveKeys(List<String> keys){
  Instant now=clock.instant();buckets.entrySet().removeIf(e->!e.getValue().until().isAfter(now));
  if(buckets.size()+keys.stream().filter(k->!buckets.containsKey(k)).count()>maxKeys)throw limited();
  for(String k:keys){Bucket b=buckets.get(k);if(b!=null&&b.count()>=(k.equals(keys.getFirst())?limit:limit*20))throw limited();}
  for(String k:keys){Bucket b=buckets.get(k);buckets.put(k,new Bucket(b==null?now.plus(window):b.until(),b==null?1:b.count()+1));}
 }
 public synchronized void success(String login){buckets.remove(key("account:"+login));}
 private String key(String value){try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8)));}catch(NoSuchAlgorithmException e){throw new IllegalStateException(e);}}
 private ApiException limited(){return new ApiException(429,"LOGIN_RATE_LIMITED","잠시 후 다시 로그인해 주세요.");}
}
