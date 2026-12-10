package com.ssafy.scope.contractv3;
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.HexFormat;
public final class JavaAiClient {
 private JavaAiClient() {}
 public static String sha256(byte[] bytes) {
  try {return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));}
  catch(java.security.NoSuchAlgorithmException e){throw new IllegalStateException(e);}
 }
 public static HttpRequest request(URI endpoint,String token,byte[] exactUtf8Json){
  if(!endpoint.getPath().equals("/internal/v3/analyses"))throw new IllegalArgumentException("v3 endpoint required");
  return HttpRequest.newBuilder(endpoint).timeout(Duration.ofSeconds(30))
   .header("Content-Type","application/json; charset=utf-8").header("X-Internal-Token",token)
   .header("X-Request-SHA256",sha256(exactUtf8Json))
   .POST(HttpRequest.BodyPublishers.ofByteArray(exactUtf8Json)).build();
 }
 public static void validateContext(AiDtos.Context requested,AiDtos.Context currentFromDatabase,AiDtos.Context echo,boolean authorized,boolean consentValid){
  if(!authorized||!consentValid)throw new IllegalStateException("AI_ACCESS_REVOKED");
  if(!requested.equals(currentFromDatabase)||!requested.equals(echo))throw new IllegalStateException("AI_RESULT_STALE");
 }
 public static String codePointSlice(String text,int start,int end){
  return text.substring(text.offsetByCodePoints(0,start),text.offsetByCodePoints(0,end));
 }
 // Serialize a typed AiDtos.*Request once with the team's Jackson mapper.
 // Retry with these same bytes and request_id. Never log token or raw source texts.
 // A response must pass schema + ID/source + current DB version/permission checks before use.
}
