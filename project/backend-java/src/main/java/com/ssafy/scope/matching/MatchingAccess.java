package com.ssafy.scope.matching;
import java.util.Set;
import com.ssafy.scope.auth.*;import com.ssafy.scope.common.*;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;
@Service @Profile("db")
public class MatchingAccess {
    private final MemberMapper members;private final MatchingMapper rows;
    public MatchingAccess(MemberMapper members,MatchingMapper rows){this.members=members;this.rows=rows;}
    // Write callers own the surrounding transaction. Lock order is actor -> posting -> counterpart/profile -> child records.
    public Member actor(boolean write){var s=SessionActor.current();var m=members.lock(s.memberId());if(m==null||m.authVersion()!=s.authVersion()||!m.accountType().equals(s.accountType())||!Set.of("ACTIVE","RESTRICTED").contains(m.status()))throw ApiException.unauthorized();if(!m.accountType().equals("USER"))throw ApiException.hidden();if(write&&!m.status().equals("ACTIVE"))throw new ApiException(403,"NEW_TRADE_NOT_ALLOWED","현재 계정은 새 추천·지원 요청·지원을 진행할 수 없습니다.");return m;}
    public MatchingMapper.Posting posting(long id,Long owner,boolean open){var p=rows.lockPosting(id);if(p==null||(owner!=null&&p.ownerId()!=owner))throw ApiException.hidden();if(open){var m=members.findPublic(p.ownerId());if(m==null||!m.status().equals("ACTIVE")||!m.accountType().equals("USER")||p.isRestricted()||!p.status().equals("OPEN")||!p.recruitDeadline().isAfter(p.dbNow()))throw new ApiException(409,"POSTING_NOT_OPEN","현재 모집 중인 공고가 아닙니다.");}return p;}
    public static long id(String s){try{long value=Long.parseLong(s);if(value>0)return value;}catch(RuntimeException ignored){}throw invalid("번호 형식을 확인해 주세요.");}
    public static ApiException invalid(String message){return new ApiException(400,"VALIDATION_FAILED",message);}
    public static void page(Long cursor,int limit){if(limit<1||limit>50||(cursor!=null&&cursor<=0))throw invalid("조회 수는1~50, 커서는 양수로 보내 주세요.");}
}
