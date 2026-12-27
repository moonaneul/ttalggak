package com.ssafy.scope.agreement;
import java.time.*;import java.util.*;import com.ssafy.scope.auth.*;import com.ssafy.scope.common.*;import com.ssafy.scope.draft.*;import com.ssafy.scope.matching.MatchingAccess;import com.ssafy.scope.review.ReviewAccess;
import com.ssafy.scope.notification.NotificationService;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.*;import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.agreement.DirectInvitationDtos.*;
@Service @Profile("db") @Transactional(isolation=Isolation.READ_COMMITTED)
public class DirectInvitationService {
 private final DirectInvitationMapper rows;
 private final MatchingAccess access;
 private final MemberMapper members;
 private final DraftService drafts;
 private final DraftMapper draftRows;
 private final DirectInvitationAccess direct;
 private final ContractDraftService contracts;
 private final ContractDraftMapper agreements;
 private final AgreementMapper supplements;
 private final IdempotentCommands commands;
 private final DraftHash hashes;
 private final JsonMapper json;
 private final NotificationService notifications;

 public DirectInvitationService(DirectInvitationMapper rows, MatchingAccess access, MemberMapper members,
         DraftService drafts, DraftMapper draftRows, DirectInvitationAccess direct, ContractDraftService contracts,
         ContractDraftMapper agreements, AgreementMapper supplements, IdempotentCommands commands,
         DraftHash hashes, JsonMapper json, NotificationService notifications) {
  this.rows = rows;
  this.access = access;
  this.members = members;
  this.drafts = drafts;
  this.draftRows = draftRows;
  this.direct = direct;
  this.contracts = contracts;
  this.agreements = agreements;
  this.supplements = supplements;
  this.commands = commands;
  this.hashes = hashes;
  this.json = json;
  this.notifications = notifications;
 }

 public Invitation invite(long draft, Invite in, String key) {
  var actor = access.actor(true);
  return commands.run(actor.id(), "DIRECT_INVITE", key, List.of(draft, in), Invitation.class, () -> {
   var scope = drafts.lockCurrentForConsultation(draft, in.expectedDraftVersion(), in.scopeHash());
   if (scope.title().isBlank() || scope.brief().isBlank() || scope.items().isEmpty())
    throw MatchingAccess.invalid("의뢰 제목·내용과 기능 또는 조건을 먼저 적어 주세요.");
   var developer = members.findLogin(in.developerLoginId());
   // The database collation can match a different spelling. Send only to the exact ID confirmed in the UI.
   if (developer == null || !developer.loginId().equals(in.developerLoginId())
           || developer.id() == actor.id() || !active(developer))
    throw MatchingAccess.invalid("초대할 다른 일반 회원의 정확한 로그인 ID를 확인해 주세요.");
   rows.expire();
   rows.cancelStale(draft);
   if (rows.active(draft) > 0) throw conflict("이 의뢰에 진행 중인 직접 초대가 있습니다.");
   var now = rows.now();
   var expires = in.expiresAt() == null ? now.plusHours(48)
           : in.expiresAt().withOffsetSameInstant(ZoneOffset.UTC).toLocalDateTime();
   if (!expires.isAfter(now) || expires.getYear() > 9999)
    throw MatchingAccess.invalid("응답 기한은 현재보다 뒤의 날짜로 지정해 주세요.");
   rows.insert(actor.id(), developer.id(), draft, expires);
   long id = rows.lastId();
   var shared = sharedDraft(json.valueToTree(scope), json);
   rows.basis(id, scope.rowVersion(), json.writeValueAsString(shared), hashes.canonical(shared));
   notifications.directInvitationReceived(developer.id(), id);
   return view(rows.find(id));
  });
 }
 public Invitation get(long id){var r=authorized(id,false);return visible(view(r),SessionActor.current().memberId());}
 public Page list(String box,Long cursor,int limit){var actor=access.actor(false);MatchingAccess.page(cursor,limit);if(!Set.of("SENT","RECEIVED").contains(box))throw MatchingAccess.invalid("SENT 또는 RECEIVED 보관함을 선택해 주세요.");rows.expire();var found=rows.list(actor.id(),box,cursor,limit+1);var result=found.stream().limit(limit).map(r->visible(view(r),actor.id())).toList();return new Page(result,found.size()>limit?result.getLast().invitationId():null);}
 public Invitation decide(long id, Decision in, String decision, String key) {
  var actor = access.actor(true);
  var result = commands.run(actor.id(), "DIRECT_" + decision, key, List.of(id, in), Invitation.class, () -> {
   var invitation = authorized(id, true);
   long responder = decision.equals("CANCELED") ? invitation.senderId() : invitation.recipientId();
   if (actor.id() != responder)
    throw new ApiException(403, "ACTION_NOT_ALLOWED", "보낸 사람만 취소하고 초대받은 개발자만 응답할 수 있습니다.");
   if (!invitation.snapshotHash().equals(in.snapshotHash())) throw ReviewAccess.stale();
   if (!invitation.status().equals("PENDING") || !invitation.expiresAt().isAfter(invitation.dbNow()))
    throw conflict("응답 가능한 초대가 아닙니다.");
   if (decision.equals("ACCEPTED") && !current(invitation)) throw ReviewAccess.stale();
   if (rows.decide(id, decision) != 1) throw conflict("응답 기한이 지났습니다.");

   switch (decision) {
    case "ACCEPTED" -> {
     rows.workspace(id);
     long workspace = rows.lastId();
     agreements.member(workspace, invitation.senderId(), "CLIENT");
     agreements.member(workspace, invitation.recipientId(), "DEVELOPER");
     draftRows.invalidateConsultations(invitation.draftId());
     rows.auditAcceptance(actor.id(), workspace, UUID.randomUUID().toString(), id, json.writeValueAsString(
             Map.of("invitationId", Long.toString(id), "snapshotHash", invitation.snapshotHash(),
                     "draftVersion", invitation.draftVersion())));
     notifications.directInvitationAccepted(invitation.senderId(), id, workspace);
    }
    case "DECLINED" -> notifications.directInvitationDeclined(invitation.senderId(), id);
    case "CANCELED" -> notifications.directInvitationCanceled(invitation.recipientId(), id);
   }
   return visible(view(rows.find(id)),actor.id());
  });
  return visible(result,actor.id());
 }
 private DirectInvitationMapper.Row authorized(long id,boolean write){var actor=access.actor(write);var peek=rows.find(id);if(peek==null||(actor.id()!=peek.senderId()&&actor.id()!=peek.recipientId()))throw ApiException.hidden();draftRows.lock(peek.draftId(),peek.senderId());return rows.lock(id);}
 private boolean current(DirectInvitationMapper.Row r){if(!active(members.findPublic(r.senderId()))||!active(members.findPublic(r.recipientId())))return false;if(r.status().equals("ACCEPTED"))return true;var d=draftRows.find(r.draftId(),r.senderId());return r.status().equals("PENDING")&&r.expiresAt().isAfter(r.dbNow())&&d!=null&&!d.linkedPosting()&&d.archivedAt()==null&&d.rowVersion()==r.draftVersion();}
 private Invitation view(DirectInvitationMapper.Row r) {
  direct.verify(r);
  var sender=members.findPublic(r.senderId());
  String status=r.status();
  if(status.equals("PENDING")&&!r.expiresAt().isAfter(r.dbNow()))status="EXPIRED";
  else if(status.equals("PENDING")&&!current(r))status="CANCELED";
  return new Invitation(Long.toString(r.id()),"DIRECT",Long.toString(r.senderId()),Long.toString(r.recipientId()),
          Long.toString(r.draftId()),r.draftVersion(),status,r.expiresAt().atOffset(ZoneOffset.UTC),
          r.snapshotHash(),current(r),r.workspaceId()==null?null:Long.toString(r.workspaceId()),
          r.workspaceId()==null?null:agreements.space(r.workspaceId()).stateEpoch(),json.readTree(r.snapshotJson()),
          r.senderSide(),sender==null?null:sender.nickname(),r.entryMode());
 }
 static tools.jackson.databind.JsonNode sharedDraft(tools.jackson.databind.JsonNode draft, JsonMapper json) {
  var allowed = json.createObjectNode();
  for (String key: List.of("draftId","rowVersion","title","brief","items","budgetMode","budgetAmountWon",
          "deadlineMode","desiredCompletionDate","scopeHash","archived","editable")) {
   if (draft.has(key)) allowed.set(key,draft.get(key));
  }
  return allowed;
 }
 // The recipient may act on the snapshot hash, but only sees the private scope after accepting.
 // Apply this to replayed decision responses as well as current reads.
 private Invitation visible(Invitation value,long actorId) {
  if(value.senderId().equals(Long.toString(actorId)))return value;
  if ("ACCEPTED".equals(value.status()) && value.workspaceId()!=null)
   return new Invitation(value.invitationId(),value.kind(),value.senderId(),value.recipientId(),value.draftId(),value.draftVersion(),
           value.status(),value.expiresAt(),value.snapshotHash(),value.basisCurrent(),value.workspaceId(),
           value.stateEpoch(),sharedDraft(value.draftSnapshot(),json),value.senderSide(),value.senderNickname(),value.entryMode());
  var preview=json.createObjectNode().put("title",value.draftSnapshot().path("title").asText());
  return new Invitation(value.invitationId(),value.kind(),value.senderId(),value.recipientId(),null,null,
          value.status(),value.expiresAt(),value.snapshotHash(),value.basisCurrent(),value.workspaceId(),
          value.stateEpoch(),preview,value.senderSide(),value.senderNickname(),value.entryMode());
 }
 public ContractDraftDtos.Draft save(long workspace,Save in,String key){var l=contracts.lock(workspace,true,true);if(l.basis().direct()==null)throw conflict("직접 초대로 시작한 계약에서만 사용할 수 있습니다.");return commands.run(l.basis().actor().id(),"DIRECT_CONTRACT_SAVE",key,List.of(workspace,in),ContractDraftDtos.Draft.class,()->{contracts.current(l,in.expectedEpoch(),null,null,null);var r=agreements.latest(workspace);if(r==null&&in.expectedDraftVersion()!=null&&in.expectedDraftVersion()!=0)throw ReviewAccess.stale();if(r!=null){if(!r.status().equals("DRAFT"))throw conflict("제출한 계약은 새 초안을 복사한 뒤 편집해 주세요.");if(in.expectedDraftVersion()==null)throw MatchingAccess.invalid("현재 계약 초안 버전을 보내 주세요.");VersionGuard.matches(r.rowVersion(),in.expectedDraftVersion());}var source=json.readValue(l.basis().direct().snapshotJson(),DraftDtos.DraftView.class);var selected=new HashMap<String,Item>();in.items().forEach(i->{if(selected.put(i.draftItemId(),i)!=null)throw MatchingAccess.invalid("같은 의뢰 항목을 중복 선택할 수 없습니다.");});if(selected.size()!=source.items().size()||!source.items().stream().allMatch(i->selected.containsKey(i.itemId())))throw MatchingAccess.invalid("초대 당시 모든 의뢰 항목을 포함·제외·미정으로 정리해 주세요.");var terms=new LinkedHashMap<String,Object>();terms.put("basisFormat","direct-invitation-contract-v1");terms.put("invitationId",Long.toString(l.basis().direct().invitationId()));terms.put("draftVersion",source.rowVersion());terms.put("invitationSnapshotHash",l.basis().direct().snapshotHash());terms.put("baseAmountWon",in.amountWon());terms.put("baseDurationDays",in.durationDays());if(r==null){agreements.insertRevision(workspace,in.amountWon(),in.durationDays(),json.writeValueAsString(terms),hashes.canonical(terms));r=agreements.revision(workspace,agreements.lastId());}var existing=agreements.items(workspace,r.id());for(var item:source.items()){var chosen=selected.get(item.itemId());if(item.state()==DraftDtos.State.EXCLUDED&&chosen.scopeType()==ContractDraftDtos.Scope.INCLUDED)throw MatchingAccess.invalid("처음 제외한 항목은 추가 기능 요청으로 협의해 주세요.");var old=existing.stream().filter(i->json.readTree(i.detailsJson()).path("draftItemId").asText().equals(item.itemId())).findFirst().orElse(null);long requirement;if(old==null){agreements.requirement(workspace,"D_"+item.itemId());requirement=agreements.lastId();agreements.item(workspace,r.id(),requirement,item.title(),chosen.text(),item.kind()==DraftDtos.Kind.FEATURE?"FUNCTION":"QUALITY",chosen.scopeType().name(),json.writeValueAsString(Map.of("draftItemId",item.itemId(),"audience",item.audience().name())));agreements.origin(workspace,r.id(),requirement,null,null,null,l.basis().actor().id(),chosen.text());}else{agreements.replaceItem(workspace,r.id(),old.requirementId(),chosen.text(),chosen.scopeType().name(),old.detailsJson());agreements.replaceOrigin(workspace,r.id(),old.requirementId(),null,null,l.basis().actor().id(),chosen.text());}}
 supplements.deleteCriteria(r.id());supplements.deletePayments(r.id());supplements.clearSupplement(r.id());String hash=contracts.snapshot(terms,agreements.items(workspace,r.id()));if(agreements.updateRevision(r.id(),r.rowVersion(),in.amountWon(),in.durationDays(),json.writeValueAsString(terms),hash)!=1||agreements.advance(workspace,l.space().stateEpoch())!=1)throw ReviewAccess.stale();agreements.audit(l.basis().actor().id(),workspace,UUID.randomUUID().toString(),"DIRECT_CONTRACT_DRAFT_SAVED",r.id(),json.writeValueAsString(Map.of("snapshotHash",hash,"amountWon",in.amountWon(),"durationDays",in.durationDays())));return contracts.get(workspace,r.id());});}
 private boolean active(Member m){return m!=null&&m.status().equals("ACTIVE")&&m.accountType().equals("USER");}
 private static ApiException conflict(String message){return new ApiException(409,"STATE_CONFLICT",message);}
}
