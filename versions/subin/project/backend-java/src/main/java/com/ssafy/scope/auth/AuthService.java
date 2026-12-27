package com.ssafy.scope.auth;
import com.ssafy.scope.common.ApiException;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.transaction.annotation.Transactional;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.UUID;
@Service @Profile("db")
public class AuthService {
 private final MemberMapper members;private final PasswordEncoder passwords;private final RegistrationPolicy policy;private final LoginThrottle throttle;private final String dummyHash;
 public AuthService(MemberMapper members,PasswordEncoder passwords,RegistrationPolicy policy,LoginThrottle throttle){this.members=members;this.passwords=passwords;this.policy=policy;this.throttle=throttle;dummyHash=passwords.encode(UUID.randomUUID().toString());}
 @Transactional public AuthDtos.MemberView signup(AuthDtos.Signup input){
  policy.check(input.termsVersion(),input.privacyVersion());checkNewPassword(input.password());
  if(!input.nickname().equals(input.nickname().strip()))throw new ApiException(400,"VALIDATION_FAILED","닉네임 앞뒤 공백을 제거해 주세요.");
  try{members.insert(input.loginId(),input.nickname(),passwords.encode(input.password()));}
  catch(DuplicateKeyException e){throw new ApiException(409,"ACCOUNT_CONFLICT","이미 사용 중인 아이디 또는 닉네임입니다.");}
  Member m=members.findLogin(input.loginId());
  var p=policy.view();members.consent(m.id(),"TERMS",p.terms().version(),p.terms().sha256());members.consent(m.id(),"PRIVACY",p.privacy().version(),p.privacy().sha256());
  return AuthDtos.MemberView.of(m);
 }
 public Member authenticate(AuthDtos.Login input,String remoteIp){
  String login=input.loginId().strip().toLowerCase(Locale.ROOT);throttle.reserve(login,remoteIp);
  Member m=members.findLogin(login);boolean valid=matches(input.password(),m==null?null:m.passwordHash());
  if(!valid||m==null||!("ACTIVE".equals(m.status())||"RESTRICTED".equals(m.status())))throw new ApiException(401,"INVALID_CREDENTIALS","아이디 또는 비밀번호를 확인해 주세요.");
  throttle.success(login);return m;
 }
 private boolean matches(String raw,String hash){
  boolean usable=hash!=null&&hash.matches("^\\$2[aby]\\$\\d{2}\\$[./A-Za-z0-9]{53}$")&&raw.getBytes(StandardCharsets.UTF_8).length<=72;
  boolean matched=passwords.matches(usable?raw:"invalid-credential-padding",usable?hash:dummyHash);return usable&&matched;
 }
 @Transactional public void logoutAll(){var a=SessionActor.current();var m=members.lock(a.memberId());if(m==null||m.authVersion()!=a.authVersion()||!m.accountType().equals(a.accountType())||!("ACTIVE".equals(m.status())||"RESTRICTED".equals(m.status())))throw ApiException.unauthorized();if(members.bumpAuthVersion(m.id(),m.authVersion())!=1)throw ApiException.unauthorized();}
 public boolean hasLocalPassword() {
  return members.hasLocalPassword(SessionActor.current().memberId());
 }
 public AuthDtos.MemberView me(){Member m=members.findPublic(SessionActor.current().memberId());if(m==null)throw ApiException.unauthorized();return AuthDtos.MemberView.of(m);}
 @Transactional public void changePassword(AuthDtos.PasswordChange input,String remoteIp){
  SessionActor actor=SessionActor.current();throttle.reserve("password-change:"+actor.memberId(),remoteIp);
  Member m=members.lock(actor.memberId());
  if(m==null||m.authVersion()!=actor.authVersion()||!("ACTIVE".equals(m.status())||"RESTRICTED".equals(m.status())))throw ApiException.unauthorized();
  if(m.passwordHash()==null)throw new ApiException(409,"PASSWORD_NOT_AVAILABLE","소셜 로그인 전용 계정은 인증 제공자에서 비밀번호를 관리해 주세요.");
  if(!matches(input.currentPassword(),m.passwordHash()))throw new ApiException(401,"INVALID_CREDENTIALS","현재 비밀번호를 확인해 주세요.");
  checkNewPassword(input.newPassword());if(input.currentPassword().equals(input.newPassword()))throw new ApiException(400,"VALIDATION_FAILED","다른 새 비밀번호를 입력해 주세요.");
  if(members.changePassword(m.id(),m.authVersion(),passwords.encode(input.newPassword()))!=1)throw new ApiException(409,"STATE_CONFLICT","다시 로그인해 주세요.");
  throttle.success("password-change:"+actor.memberId());
 }
 private void checkNewPassword(String raw){if(raw.codePointCount(0,raw.length())<12||raw.getBytes(StandardCharsets.UTF_8).length>72)throw new ApiException(400,"VALIDATION_FAILED","비밀번호는 12자 이상, UTF-8 72바이트 이하여야 합니다.");}
}
