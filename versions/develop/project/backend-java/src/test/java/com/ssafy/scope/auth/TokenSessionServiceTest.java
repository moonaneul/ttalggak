package com.ssafy.scope.auth;

import com.nimbusds.jose.*;
import com.nimbusds.jose.crypto.MACSigner;
import com.nimbusds.jwt.*;
import com.ssafy.scope.common.ApiException;
import java.time.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class TokenSessionServiceTest {
 static final String KEY="c3ludGhldGljLW9ubHktcG9saWN5LXNpZ25pbmcta2V5LTIwMjYtMDAx";
 String token(JWSHeader header,JWTClaimsSet claims)throws Exception{var jwt=new SignedJWT(header,claims);jwt.sign(new MACSigner(Base64.getDecoder().decode(KEY)));return jwt.serialize();}
 JWTClaimsSet.Builder claims(){var now=Instant.parse("2026-12-11T03:00:00Z");return new JWTClaimsSet.Builder().issuer("ddalkkak").audience("ddalkkak-api").subject("10").issueTime(Date.from(now)).notBeforeTime(Date.from(now)).expirationTime(Date.from(now.plusSeconds(60))).jwtID("synthetic-jti").claim("sid","synthetic-session").claim("av",0L);}
 JWSHeader header(){return new JWSHeader.Builder(JWSAlgorithm.HS256).type(new JOSEObjectType("at+jwt")).build();}
 @Test void wrongIssuerAudienceTypeCriticalHeaderAndUnsignedInputAreRejectedBeforeDatabaseUse()throws Exception{
  var members=mock(MemberMapper.class);var rows=mock(TokenSessionMapper.class);var s=new TokenSessionService(members,rows,KEY,60,3600);
  for(String value:List.of(token(header(),claims().issuer("foreign").build()),token(header(),claims().audience("foreign").build()),token(new JWSHeader.Builder(JWSAlgorithm.HS256).type(JOSEObjectType.JWT).build(),claims().build()),token(new JWSHeader.Builder(JWSAlgorithm.HS256).type(new JOSEObjectType("at+jwt")).criticalParams(Set.of("unsupported")).customParam("unsupported",true).build(),claims().build()),new PlainJWT(claims().build()).serialize()))assertThrows(ApiException.class,()->s.authenticate(value));
  verifyNoInteractions(members,rows);
 }
 @Test void expiryFutureIssuedAtAndLongerThanConfiguredTtlCannotUseValidSignature()throws Exception{
  var members=mock(MemberMapper.class);var rows=mock(TokenSessionMapper.class);var now=LocalDateTime.parse("2026-12-11T03:00:00");when(rows.find("synthetic-session")).thenReturn(new TokenSessionMapper.Row("synthetic-session",10,0,"USER",now.plusHours(1),null,now));when(members.findPublic(10)).thenReturn(new Member(10,"synthetic","synthetic",null,"USER","ACTIVE",0));var s=new TokenSessionService(members,rows,KEY,60,3600);
  assertNotNull(s.authenticate(token(header(),claims().build())));
  for(var c:List.of(claims().expirationTime(Date.from(now.toInstant(ZoneOffset.UTC))),claims().issueTime(Date.from(now.plusSeconds(10).toInstant(ZoneOffset.UTC))),claims().expirationTime(Date.from(now.plusSeconds(61).toInstant(ZoneOffset.UTC))),claims().subject("20"),claims().claim("av",1L)))assertThrows(ApiException.class,()->s.authenticate(token(header(),c.build())));
 }
 @Test void missingWeakKeyAndImplicitLifetimesCannotEnableJwt(){var m=mock(MemberMapper.class);var r=mock(TokenSessionMapper.class);assertThrows(IllegalArgumentException.class,()->new TokenSessionService(m,r,"",60,3600));assertThrows(IllegalArgumentException.class,()->new TokenSessionService(m,r,KEY,0,3600));assertThrows(IllegalArgumentException.class,()->new TokenSessionService(m,r,KEY,60,30));}
}
