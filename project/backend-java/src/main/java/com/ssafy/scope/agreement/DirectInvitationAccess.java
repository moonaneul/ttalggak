package com.ssafy.scope.agreement;
import com.ssafy.scope.auth.*;import com.ssafy.scope.common.*;import com.ssafy.scope.draft.*;import com.ssafy.scope.matching.MatchingAccess;import com.ssafy.scope.review.ReviewAccess;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
@Service @Profile("db")
public class DirectInvitationAccess {
 private final DirectInvitationMapper rows;private final MatchingAccess access;private final MemberMapper members;private final DraftMapper drafts;private final DraftHash hashes;private final JsonMapper json;
 public DirectInvitationAccess(DirectInvitationMapper rows,MatchingAccess access,MemberMapper members,DraftMapper drafts,DraftHash hashes,JsonMapper json){this.rows=rows;this.access=access;this.members=members;this.drafts=drafts;this.hashes=hashes;this.json=json;}
 ReviewAccess.Basis authorize(long id,boolean owner,boolean write){var actor=access.actor(write);var b=load(id,actor);if(b==null||(owner&&b.clientId()!=actor.id()))throw ApiException.hidden();return b;}
 ReviewAccess.Basis worker(long id,long owner){var actor=members.lock(owner);var b=actor==null?null:load(id,actor);return b==null||b.clientId()!=owner?null:b;}
 private ReviewAccess.Basis load(long id,Member actor){var peek=rows.find(id);if(peek==null||(actor.id()!=peek.senderId()&&actor.id()!=peek.recipientId()))return null;drafts.lock(peek.draftId(),peek.senderId());var r=rows.lock(id);if(r==null||!r.status().equals("ACCEPTED")||r.workspaceId()==null)return null;verify(r);return new ReviewAccess.Basis(actor,null,null,null,new ReviewAccess.Direct(r.id(),r.senderId(),r.recipientId(),r.draftVersion(),r.snapshotHash(),r.snapshotJson(),r.dbNow()));}
 void verify(DirectInvitationMapper.Row r){if(!hashes.canonical(json.readTree(r.snapshotJson())).equals(r.snapshotHash()))throw new ApiException(409,"SNAPSHOT_INVALID","초대 당시 의뢰 내용을 확인할 수 없습니다.");}
 boolean matches(ReviewAccess.Basis b,JsonNode t){var d=b.direct();return t.path("basisFormat").asText().equals("direct-invitation-contract-v1")&&t.path("invitationId").asText().equals(Long.toString(d.invitationId()))&&t.path("draftVersion").asLong(-1)==d.draftVersion()&&t.path("invitationSnapshotHash").asText().equals(d.snapshotHash())&&active(d.clientId())&&active(d.developerId());}
 private boolean active(long id){var m=members.findPublic(id);return m!=null&&m.status().equals("ACTIVE")&&m.accountType().equals("USER");}
}
