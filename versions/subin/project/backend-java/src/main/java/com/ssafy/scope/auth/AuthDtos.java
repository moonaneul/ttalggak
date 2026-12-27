package com.ssafy.scope.auth;
import jakarta.validation.constraints.*;
public final class AuthDtos {
 private AuthDtos(){}
 public record Signup(@NotNull @Pattern(regexp="[a-z0-9_]{4,20}",message="아이디는 영문 소문자·숫자·밑줄 4~20자입니다.") String loginId,
  @NotBlank @Size(min=2,max=20) String nickname,@NotNull @Size(min=12,max=72) String password,
  @NotBlank @Size(max=40) String termsVersion,@NotBlank @Size(max=40) String privacyVersion){
  @Override public String toString(){return "Signup[redacted]";}
 }
 public record Login(@NotBlank @Size(max=20) String loginId,@NotNull @Size(min=1,max=72) String password){@Override public String toString(){return "Login[redacted]";}}
 public record PasswordChange(@NotNull @Size(min=1,max=72) String currentPassword,@NotNull @Size(min=12,max=72) String newPassword){@Override public String toString(){return "PasswordChange[redacted]";}}
 public record MemberView(String memberId,String loginId,String nickname,String accountType,String status){public static MemberView of(Member m){return new MemberView(Long.toString(m.id()),m.loginId(),m.nickname(),m.accountType(),m.status());}}
}
