package com.ssafy.scope.auth;

import com.nimbusds.jose.*;
import com.nimbusds.jose.crypto.*;
import com.nimbusds.jwt.*;
import com.ssafy.scope.common.ApiException;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.time.*;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.*;

@Service @Profile("db") @ConditionalOnProperty(name="app.auth.jwt.enabled",havingValue="true")
@Transactional(isolation=Isolation.READ_COMMITTED)
public class TokenSessionService {
    public enum LogoutScope { CURRENT, ALL }
    public record Access(SessionActor actor,String sessionId) {}
    public record Issued(String accessToken,String refreshToken,long expiresInSeconds) {
        @Override public String toString(){return "Issued[redacted]";}
    }
    private static final String ISSUER="ddalkkak",AUDIENCE="ddalkkak-api";
    private final MemberMapper members;
    private final TokenSessionMapper rows;
    private final byte[] key;
    private final long accessSeconds,refreshSeconds;
    private final SecureRandom random=new SecureRandom();
    public TokenSessionService(MemberMapper members,TokenSessionMapper rows,
        @Value("${app.auth.jwt.secret-base64}")String secret,
        @Value("${app.auth.jwt.access-seconds}")long accessSeconds,
        @Value("${app.auth.jwt.refresh-seconds}")long refreshSeconds){
        this.members=members;this.rows=rows;
        try{this.key=Base64.getDecoder().decode(secret);}catch(IllegalArgumentException e){throw new IllegalArgumentException("JWT key must be Base64");}
        if(key.length<32||accessSeconds<1||refreshSeconds<accessSeconds||refreshSeconds>Integer.MAX_VALUE)throw new IllegalArgumentException("JWT key and lifetimes must be explicitly configured");
        this.accessSeconds=accessSeconds;this.refreshSeconds=refreshSeconds;
    }
    public Issued create(Member authenticated){
        var m=members.lock(authenticated.id());
        if(m==null||m.authVersion()!=authenticated.authVersion()||!valid(m))throw ApiException.unauthorized();
        String id=UUID.randomUUID().toString();rows.create(id,m.id(),m.authVersion(),m.accountType(),refreshSeconds);return issue(m,rows.find(id));
    }
    private Issued issue(Member m,TokenSessionMapper.Row session){
        Instant now=session.dbNow().toInstant(ZoneOffset.UTC);
        Instant expires=now.plusSeconds(accessSeconds);Instant sessionEnd=session.expiresAt().toInstant(ZoneOffset.UTC);if(expires.isAfter(sessionEnd))expires=sessionEnd;
        var claims=new JWTClaimsSet.Builder().issuer(ISSUER).audience(AUDIENCE).subject(Long.toString(m.id()))
            .issueTime(Date.from(now)).notBeforeTime(Date.from(now)).expirationTime(Date.from(expires))
            .jwtID(UUID.randomUUID().toString()).claim("sid",session.id()).claim("av",m.authVersion()).build();
        try{
            var jwt=new SignedJWT(new JWSHeader.Builder(JWSAlgorithm.HS256).type(new JOSEObjectType("at+jwt")).build(),claims);jwt.sign(new MACSigner(key));
            byte[] bytes=new byte[32];random.nextBytes(bytes);String refresh=Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);rows.refresh(session.id(),hash(refresh));
            return new Issued(jwt.serialize(),refresh,Math.max(0,Duration.between(now,expires).getSeconds()));
        }catch(JOSEException e){throw new IllegalStateException("Cannot issue signed token",e);}
    }
    // A replay revokes the family and must commit that revocation even though HTTP returns 401.
    @Transactional(noRollbackFor=RejectedRefresh.class,isolation=Isolation.READ_COMMITTED)
    public Issued rotate(String refresh){
        var credential=rows.credential(hashChecked(refresh));if(credential==null)throw new RejectedRefresh();
        var peek=rows.find(credential.sessionId());if(peek==null)throw new RejectedRefresh();
        var m=members.lock(peek.memberId());var session=rows.lock(peek.id());
        if(!usable(session,m))throw new RejectedRefresh();
        credential=rows.credential(hash(refresh));
        if(credential==null||credential.consumedAt()!=null||rows.consume(credential.tokenHash())!=1){rows.revoke(session.id());throw new RejectedRefresh();}
        return issue(m,session);
    }
    public Access authenticate(String raw){
        if(raw==null||raw.length()>8192)throw ApiException.unauthorized();
        try{
            var jwt=SignedJWT.parse(raw);var h=jwt.getHeader();
            if(!JWSAlgorithm.HS256.equals(h.getAlgorithm())||!new JOSEObjectType("at+jwt").equals(h.getType())||h.getCriticalParams()!=null&&!h.getCriticalParams().isEmpty()||!jwt.verify(new MACVerifier(key)))throw ApiException.unauthorized();
            var c=jwt.getJWTClaimsSet();
            if(!ISSUER.equals(c.getIssuer())||!List.of(AUDIENCE).equals(c.getAudience())||c.getExpirationTime()==null||c.getIssueTime()==null||c.getNotBeforeTime()==null||c.getJWTID()==null)throw ApiException.unauthorized();
            var session=rows.find(c.getStringClaim("sid"));var m=session==null?null:members.findPublic(session.memberId());
            if(!usable(session,m)||!Long.toString(m.id()).equals(c.getSubject())||c.getLongClaim("av")==null||c.getLongClaim("av")!=m.authVersion())throw ApiException.unauthorized();
            Instant now=session.dbNow().toInstant(ZoneOffset.UTC), exp=c.getExpirationTime().toInstant();
            if(!exp.isAfter(now)||c.getNotBeforeTime().toInstant().isAfter(now)||c.getIssueTime().toInstant().isAfter(now)||!exp.isAfter(c.getIssueTime().toInstant())||Duration.between(c.getIssueTime().toInstant(),exp).getSeconds()>accessSeconds||exp.isAfter(session.expiresAt().toInstant(ZoneOffset.UTC)))throw ApiException.unauthorized();
            return new Access(new SessionActor(m.id(),m.authVersion(),m.accountType()),session.id());
        }catch(java.text.ParseException|JOSEException|IllegalArgumentException e){throw ApiException.unauthorized();}
    }
    public void logout(String id,LogoutScope scope){
        var peek=rows.find(id);if(peek==null)throw ApiException.unauthorized();
        var m=members.lock(peek.memberId());var s=rows.lock(id);if(!usable(s,m))throw ApiException.unauthorized();
        if(scope==null)throw new ApiException(400,"LOGOUT_SCOPE_REQUIRED","현재 로그인 또는 모든 로그인 중 범위를 선택해 주세요.");
        if(scope==LogoutScope.ALL){rows.revokeAll(m.id());if(members.bumpAuthVersion(m.id(),m.authVersion())!=1)throw ApiException.unauthorized();}
        else rows.revoke(id);
    }
    public void cleanupExpired(){rows.cleanupSessions();}
    private boolean valid(Member m){return m!=null&&Set.of("ACTIVE","RESTRICTED").contains(m.status());}
    private boolean usable(TokenSessionMapper.Row s,Member m){return s!=null&&valid(m)&&m.authVersion()==s.authVersion()&&m.accountType().equals(s.accountType())&&s.revokedAt()==null&&s.expiresAt().isAfter(s.dbNow());}
    private static String hashChecked(String value){if(value==null||!value.matches("[A-Za-z0-9_-]{43}"))throw new RejectedRefresh();return hash(value);}
    private static String hash(String value){try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.US_ASCII)));}catch(NoSuchAlgorithmException e){throw new IllegalStateException(e);}}
    public static class RejectedRefresh extends ApiException {public RejectedRefresh(){super(401,"REFRESH_REJECTED","다시 로그인해 주세요.");}}
}
