package com.ssafy.scope.review;
import java.util.Set;
import com.ssafy.scope.auth.*;import com.ssafy.scope.common.*;import com.ssafy.scope.matching.*;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;
@Service @Profile("db")
public class ReviewAccess {
    public record Direct(long invitationId,long clientId,long developerId,long draftVersion,String snapshotHash,String snapshotJson,java.time.LocalDateTime dbNow) {}
    public record Basis(Member actor,MatchingMapper.Posting posting,ReviewMapper.Head head,MatchingDtos.Application application,Direct direct) {
      public Basis(Member a,MatchingMapper.Posting p,ReviewMapper.Head h,MatchingDtos.Application x){this(a,p,h,x,null);}
      public long clientId(){return direct==null?posting.ownerId():direct.clientId();}
      public long developerId(){return direct==null?head.applicantId():direct.developerId();}
      public java.time.LocalDateTime dbNow(){return direct==null?posting.dbNow():direct.dbNow();}
    }
    private final MatchingAccess access;private final MatchingMapper matching;private final ReviewMapper rows;private final MemberMapper members;private final MatchingService applications;
    public ReviewAccess(MatchingAccess access,MatchingMapper matching,ReviewMapper rows,MemberMapper members,MatchingService applications){this.access=access;this.matching=matching;this.rows=rows;this.members=members;this.applications=applications;}
    public Basis authorize(long id,boolean ownerOnly,boolean write){var actor=access.actor(write);var b=load(id,actor);if(b==null||(actor.id()!=b.posting().ownerId()&&actor.id()!=b.head().applicantId())||(ownerOnly&&actor.id()!=b.posting().ownerId()))throw ApiException.hidden();return b;}
    public Basis worker(long id,long owner){var m=members.lock(owner);if(m==null)return null;var b=load(id,m);return b==null||b.posting().ownerId()!=owner?null:b;}
    private Basis load(long id,Member actor){var peek=rows.head(id);if(peek==null)return null;var p=matching.lockPosting(peek.postingId());var h=rows.lockHead(id);if(p==null||h==null||h.postingId()!=p.id()||(actor.id()!=p.ownerId()&&actor.id()!=h.applicantId()))return null;var row=matching.application(id);if(row==null||row.revisionId()!=h.revisionId())return null;return new Basis(actor,p,h,applications.decodeSnapshot(row));}
    public boolean current(Basis b){var p=b.posting();var h=b.head();boolean negotiating=p.status().equals("MATCHED")&&h.status().equals("ACCEPTED")&&rows.negotiating(h.id())==1;if(p.isRestricted()||(!negotiating&&(!Set.of("OPEN","PAUSED","EXPIRED").contains(p.status())||!Set.of("SUBMITTED","RECONFIRM","OFFERED").contains(h.status())))||!b.application().postingRevisionId().equals(Long.toString(p.revisionId())))return false;var owner=members.findPublic(p.ownerId());var developer=members.findPublic(h.applicantId());return active(owner)&&active(developer);}
    private boolean active(Member m){return m!=null&&m.accountType().equals("USER")&&m.status().equals("ACTIVE");}
    public void require(Basis b,long version,String postingRevision,String applicationRevision){if(!current(b))throw stale();VersionGuard.matches(b.head().rowVersion(),version);if(!Long.toString(b.posting().revisionId()).equals(postingRevision)||!Long.toString(b.head().revisionId()).equals(applicationRevision))throw stale();}
    public boolean threadCurrent(Basis b,ReviewMapper.ThreadRow t){return current(b)&&t.postingId()==b.posting().id()&&t.postingRevisionId()==b.posting().revisionId()&&t.applicationId()==b.head().id()&&t.applicationRevisionId()!=null&&t.applicationRevisionId()==b.head().revisionId();}
    public static ApiException stale(){return new ApiException(409,"STALE_REVISION","공고·지원서·협의 기준이 변경되었습니다. 최신 내용을 확인해 주세요.");}
}
