package com.ssafy.scope.auth;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.workspace.WorkspaceMapper;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
@Service @Profile("db")
public class AccessPolicy {
 private final MemberMapper members;private final WorkspaceMapper spaces;
 public AccessPolicy(MemberMapper members,WorkspaceMapper spaces){this.members=members;this.spaces=spaces;}
 private Member current(boolean lock){
  var session = SessionActor.current();
  var member = lock ? members.lock(session.memberId()) : members.findPublic(session.memberId());
  if (member == null || member.authVersion() != session.authVersion() || !member.accountType().equals(session.accountType())
          || !("ACTIVE".equals(member.status()) || "RESTRICTED".equals(member.status()))) {
   throw ApiException.unauthorized();
  }
  return member;
 }
 public void requireNewTrade(){
  var member = current(false);
  if (!"USER".equals(member.accountType()) || !"ACTIVE".equals(member.status())) {
   throw new ApiException(403,"NEW_TRADE_NOT_ALLOWED","현재 계정은 새 거래를 시작할 수 없습니다.");
  }
 }
 private Member user(Member member){
  if (!"USER".equals(member.accountType())) throw ApiException.hidden();
  return member;
 }
 public Member requireUser(){return user(current(false));}
 public Member lockUser(){return user(current(true));}
 public Member requireAdmin(boolean lock){
  var member = current(lock);
  if (!"ADMIN".equals(member.accountType()) || !"ACTIVE".equals(member.status())) {
   throw new ApiException(403,"ACTION_NOT_ALLOWED","활성 관리자 계정이 필요합니다.");
  }
  return member;
 }
 public WorkspaceMapper.Row requireWorkspace(long id,String side){
  Member m=requireUser();
  WorkspaceMapper.Row row=spaces.findForMember(id,m.id());if(row==null)throw ApiException.hidden();
  if(side!=null&&!side.equals(row.side()))throw new ApiException(403,"ACTION_NOT_ALLOWED","프로젝트 역할에 맞는 작업만 할 수 있습니다.");return row;
 }
}
