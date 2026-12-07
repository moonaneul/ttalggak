package com.ssafy.scope.agreement;
import com.ssafy.scope.auth.*;import com.ssafy.scope.common.*;import com.ssafy.scope.matching.MatchingAccess;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;
@Service @Profile("db")
public class ChangeAccess {
 record Basis(ContractDraftService.Locked locked,AgreementDtos.Confirmed agreement) {}
 private final ContractDraftService drafts;private final AgreementService agreements;private final MemberMapper members;private final ChangeMapper rows;
 public ChangeAccess(ContractDraftService drafts,AgreementService agreements,MemberMapper members,ChangeMapper rows){this.drafts=drafts;this.agreements=agreements;this.members=members;this.rows=rows;}
 ContractDraftService.Locked lock(long workspace,String side,boolean write){var l=drafts.lock(workspace,false,write);long allowed=side==null?l.basis().actor().id():side.equals("CLIENT")?l.basis().posting().ownerId():l.basis().head().applicantId();if(allowed!=l.basis().actor().id())throw new ApiException(403,"ACTION_NOT_ALLOWED","프로젝트 역할에 맞는 작업만 할 수 있습니다.");return l;}
 ContractDraftService.Locked worker(long space,long owner){return drafts.workerLock(space,owner);}
 Basis current(ContractDraftService.Locked l,long base){if(!l.space().phase().equals("DEVELOPING"))throw stale();for(long id:new long[]{l.basis().posting().ownerId(),l.basis().head().applicantId()}){var m=members.findPublic(id);if(m==null||!m.accountType().equals("USER")||!m.status().equals("ACTIVE"))throw stale();}var a=agreements.confirmed(l);if(!a.revisionId().equals(Long.toString(base)))throw stale();return new Basis(l,a);}
 void require(ContractDraftService.Locked l,ChangeMapper.Request r,long version,long epoch,String base){VersionGuard.matches(l.space().stateEpoch(),epoch);VersionGuard.matches(r.rowVersion(),version);if(r.workspaceId()!=l.space().id()||r.baseRevisionId()!=MatchingAccess.id(base)||!java.util.Set.of("WAITING","DISCUSSING").contains(r.status()))throw stale();current(l,r.baseRevisionId());}
 ChangeMapper.Request request(long id){var r=rows.request(id);if(r==null)throw ApiException.hidden();return r;}
 boolean basisCurrent(ContractDraftService.Locked l,ChangeMapper.Request r){try{return java.util.Set.of("WAITING","DISCUSSING").contains(r.status())&&current(l,r.baseRevisionId())!=null;}catch(ApiException ex){return false;}}
 static ApiException stale(){return new ApiException(409,"STALE_REVISION","확정 계약·추가 요청·변경 협의 기준이 바뀌었습니다. 최신 내용을 확인해 주세요.");}
}
