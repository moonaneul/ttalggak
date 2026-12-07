package com.ssafy.scope.auth;
import com.ssafy.scope.common.ApiException;
import org.springframework.stereotype.Component;
import org.springframework.context.annotation.Profile;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.io.IOException;
@Component @Profile("db")
public class RegistrationPolicy {
 public record Document(String version,String content,String sha256){}
 public record View(String status,Document terms,Document privacy){}
 private final View view;
 public RegistrationPolicy(@Value("${app.registration.terms-version:dev-v1}")String tv,@Value("${app.registration.privacy-version:dev-v1}")String pv,
  @Value("${app.registration.status:DRAFT}")String status,
  @Value("${app.registration.terms-resource:classpath:policies/terms-dev.txt}")Resource terms,
  @Value("${app.registration.privacy-resource:classpath:policies/privacy-dev.txt}")Resource privacy)throws IOException{
  if(tv.isBlank()||pv.isBlank()||tv.length()>40||pv.length()>40||!(status.equals("DRAFT")||status.equals("APPROVED")))throw new IllegalArgumentException("Invalid registration policy configuration");
  view=new View(status,doc(tv,terms),doc(pv,privacy));
 }
 private Document doc(String version,Resource resource)throws IOException{
  try{byte[] bytes=resource.getContentAsByteArray();return new Document(version,new String(bytes,StandardCharsets.UTF_8),HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)));}
  catch(java.security.NoSuchAlgorithmException ex){throw new IllegalStateException(ex);}
 }
 public View view(){return view;}
 public void check(String tv,String pv){if(!view.terms().version().equals(tv)||!view.privacy().version().equals(pv))throw new ApiException(409,"POLICY_VERSION_CHANGED","가입 안내를 다시 확인해 주세요.");}
}
