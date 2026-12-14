package com.ssafy.scope.auth;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.workspace.WorkspaceMapper;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
@Service @Profile("db")
public class AccessPolicy {
 private final MemberMapper members;private final WorkspaceMapper spaces;
 public AccessPolicy(MemberMapper members,WorkspaceMapper spaces){this.members=members;this.spaces=spaces;}
 private Member current(){SessionActor a=SessionActor.current();Member m=members.findPublic(a.memberId());if(m==null||m.authVersion()!=a.authVersion()||!m.accountType().equals(a.accountType())||!("ACTIVE".equals(m.status())||"RESTRICTED".equals(m.status())))throw ApiException.unauthorized();return m;}
 public void requireNewTrade(){Member m=current();if(!"USER".equals(m.accountType())||!"ACTIVE".equals(m.status()))throw new ApiException(403,"NEW_TRADE_NOT_ALLOWED","현재 계정은 새 거래를 시작할 수 없습니다.");}
 public Member requireUser(){Member m=current();if(!"USER".equals(m.accountType()))throw ApiException.hidden();return m;}
 public WorkspaceMapper.Row requireWorkspace(long id,String side){
  Member m=requireUser();
  WorkspaceMapper.Row row=spaces.findForMember(id,m.id());if(row==null)throw ApiException.hidden();
  if(side!=null&&!side.equals(row.side()))throw new ApiException(403,"ACTION_NOT_ALLOWED","프로젝트 역할에 맞는 작업만 할 수 있습니다.");return row;
 }
}
