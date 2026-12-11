package com.ssafy.scope.auth;

import com.ssafy.scope.common.*;
import com.ssafy.scope.notification.persistence.NotificationMapper;
import java.util.*;
import org.springframework.context.annotation.Profile;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.*;

@Service @Profile("db") @Transactional(isolation=Isolation.READ_COMMITTED)
public class MemberLifecycleService {
    public record ActiveWorkspace(String workspaceId,String phase) {}
    public record Request(java.time.OffsetDateTime requestedAt,java.time.OffsetDateTime completedAt) {}
    public record Preview(boolean canWithdraw,List<ActiveWorkspace> activeWorkspaces,Request request,String nextAction) {}
    public record Withdrawal(String status,boolean authenticationRevoked) {}
    private final MemberMapper members;
    private final MemberLifecycleMapper rows;
    private final NotificationMapper notifications;
    private final IdempotentCommands commands;
    public MemberLifecycleService(MemberMapper members,MemberLifecycleMapper rows,NotificationMapper notifications,IdempotentCommands commands){this.members=members;this.rows=rows;this.notifications=notifications;this.commands=commands;}
    private Member actor(){
        var a=SessionActor.current();var m=members.lock(a.memberId());
        if(m==null||m.authVersion()!=a.authVersion()||!m.accountType().equals(a.accountType())||!Set.of("ACTIVE","RESTRICTED").contains(m.status()))throw ApiException.unauthorized();
        if(!m.accountType().equals("USER"))throw ApiException.hidden();return m;
    }
    public AuthDtos.MemberView nickname(String nickname,String expected,String key){
        var m=actor();
        if(!nickname.equals(nickname.strip()))throw new ApiException(400,"VALIDATION_FAILED","닉네임 앞뒤 공백을 제거해 주세요.");
        return commands.run(m.id(),"MEMBER_NICKNAME",key,List.of(nickname,expected),AuthDtos.MemberView.class,()->{
            if(!m.nickname().equals(expected))throw new ApiException(409,"STALE_REVISION","현재 닉네임을 다시 확인해 주세요.");
            try{if(rows.nickname(m.id(),nickname,expected)!=1)throw new ApiException(409,"STALE_REVISION","회원 정보가 변경되었습니다.");}
            catch(DuplicateKeyException e){throw new ApiException(409,"ACCOUNT_CONFLICT","이미 사용 중인 닉네임입니다.");}
            return AuthDtos.MemberView.of(members.findPublic(m.id()));
        });
    }
    public Preview preview(){var m=actor();return preview(m.id());}
    private Preview preview(long id){var blockers=rows.blockers(id);var stored=rows.request(id);var request=stored==null?null:new Request(stored.requestedAt().atOffset(java.time.ZoneOffset.UTC),stored.completedAt()==null?null:stored.completedAt().atOffset(java.time.ZoneOffset.UTC));return new Preview(blockers.isEmpty(),blockers.stream().map(x->new ActiveWorkspace(Long.toString(x.workspaceId()),x.phase())).toList(),request,blockers.isEmpty()?"CONFIRM_WITHDRAWAL":"FINISH_OR_STOP_EXISTING_CONTRACT");}
    public Preview request(){var m=actor();rows.requestWithdrawal(m.id());return preview(m.id());}
    public Withdrawal withdraw(){
        var m=actor();
        // Use existing trade locks before counting workspaces; accepting a pending invitation
        // must not race with the account leaving the service.
        rows.lockDrafts(m.id());rows.lockPostings(m.id());rows.lockInvitations(m.id());
        if(!rows.blockers(m.id()).isEmpty())throw new ApiException(409,"ACTIVE_CONTRACTS","탈퇴 요청을 접수하고 진행 중인 계약의 종료 또는 중단 절차를 먼저 확인해 주세요.");
        rows.requestWithdrawal(m.id());
        for(long posting:rows.cancelingPostings(m.id()))notifications.applicants(posting,"POSTING_CANCELED:WITHDRAWAL:"+posting);
        rows.cancelSelections(m.id());rows.cancelInvitations(m.id());rows.withdrawApplications(m.id());rows.closeApplications(m.id());rows.closePostings(m.id());
        rows.eraseExperiences(m.id());rows.eraseSkills(m.id());rows.eraseProfile(m.id());rows.eraseSocial(m.id());rows.eraseDrafts(m.id());rows.eraseNotifications(m.id());rows.invalidateAi(m.id());rows.eraseCommandResponses(m.id());rows.revokeTokens(m.id());rows.eraseRefresh(m.id());
        // Replace mutable identifiers but preserve the stable FK identity and immutable trade evidence.
        String placeholder="~"+UUID.randomUUID().toString().replace("-","").substring(0,19);
        if(rows.pseudonymize(m.id(),placeholder)!=1)throw new ApiException(409,"STATE_CONFLICT","회원 상태를 다시 확인해 주세요.");
        rows.retentionReview(m.id());rows.completed(m.id());
        return new Withdrawal("WITHDRAWN",true);
    }
}
