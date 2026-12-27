package com.ssafy.scope.agreement;
import java.time.*;import java.util.*;
import com.ssafy.scope.common.*;import com.ssafy.scope.draft.DraftHash;import com.ssafy.scope.matching.*;import com.ssafy.scope.posting.PostingMapper;import com.ssafy.scope.review.*;
import com.ssafy.scope.notification.NotificationService;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.*;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.agreement.ContractDraftDtos.*;
@Service @Profile("db")
@Transactional(isolation=Isolation.READ_COMMITTED)
public class ContractDraftService {
 private final ContractDraftMapper rows;private final AgreementMapper agreements;private final ReviewAccess access;private final ReviewMapper review;private final PostingMapper postings;private final IdempotentCommands commands;private final DraftHash hashes;private final JsonMapper json;private final DirectInvitationAccess direct;
 private final NotificationService notifications;
 public ContractDraftService(ContractDraftMapper rows,AgreementMapper agreements,ReviewAccess access,ReviewMapper review,PostingMapper postings,IdempotentCommands commands,DraftHash hashes,JsonMapper json,DirectInvitationAccess direct,NotificationService notifications){this.rows=rows;this.agreements=agreements;this.access=access;this.review=review;this.postings=postings;this.commands=commands;this.hashes=hashes;this.json=json;this.direct=direct;this.notifications=notifications;}
 public Offer offer(long posting, OfferInput in, String key) {
     long app = MatchingAccess.id(in.applicationId());
     var basis = access.authorize(app, true, true);
     if (basis.posting().id() != posting) throw ApiException.hidden();
     return commands.run(basis.actor().id(), "SELECTION_OFFER", key, List.of(posting, in), Offer.class, () -> {
         access.require(basis, in.expectedApplicationVersion(), in.postingRevisionId(), in.applicationRevisionId());
         VersionGuard.matches(basis.posting().rowVersion(), in.expectedPostingVersion());
         selectable(basis);
         var expires = in.expiresAt().withOffsetSameInstant(ZoneOffset.UTC).toLocalDateTime();
         if (expires.getYear() > 9999 || !expires.isAfter(basis.posting().dbNow())) {
             throw MatchingAccess.invalid("응답 기한은 현재 시각 이후의 저장 가능한 날짜로 지정해 주세요.");
         }
         rows.expire(posting);
         if (rows.active(posting) > 0) throw conflict("선정 요청이 이미 진행 중입니다.");
         rows.insertOffer(posting, app, basis.head().revisionId(), basis.posting().revisionId(), expires);
         long offerId = rows.lastId();
         notifications.selectionRequested(basis.head().applicantId(), offerId, app);
         return offerView(basis, rows.offer(offerId));
     });
 }
 public Offer latestOffer(long applicationId) {
     var basis = access.authorize(applicationId, false, false);
     var offer = rows.latestOffer(applicationId);
     return offer == null ? null : offerView(basis, offer);
 }
 public Offer getOffer(long id){var o=requiredOffer(id);var b=access.authorize(o.applicationId(),false,false);rows.expire(o.postingId());return offerView(b,rows.offer(id));}
 public Offer accept(long id, Accept in, String key) {
     var offer = requiredOffer(id);
     var basis = access.authorize(offer.applicationId(), false, true);
     long developer = basis.head().applicantId();
     if (basis.actor().id() != developer) throw forbidden("해당 개발자만 선정 요청에 응답할 수 있습니다.");
     return commands.run(developer, "SELECTION_ACCEPT", key, List.of(id, in), Offer.class, () -> {
         var current = rows.lockOffer(id);
         pending(current, basis);
         access.require(basis, in.expectedApplicationVersion(), in.postingRevisionId(), in.applicationRevisionId());
         selectable(basis);
         if (current.applicationRevisionId() != basis.head().revisionId()
                 || current.postingRevisionId() != basis.posting().revisionId()) throw ReviewAccess.stale();

         long application = basis.head().id();
         if (rows.decide(id, "ACCEPTED") != 1
                 || rows.acceptApplication(application, basis.head().rowVersion()) != 1
                 || rows.match(basis.posting().id(), basis.posting().rowVersion()) != 1) throw ReviewAccess.stale();
         review.invalidate(application);
         rows.insertWorkspace(id);
         long workspace = rows.lastId();
         long client = basis.posting().ownerId();
         rows.member(workspace, client, "CLIENT");
         rows.member(workspace, developer, "DEVELOPER");
         notifications.selectionAccepted(client, id, application, workspace);
         return offerView(access.authorize(application, false, false), rows.offer(id));
     });
 }
 public Offer decide(long id, String decision, String key) {
     var offer = requiredOffer(id);
     boolean canceling = decision.equals("CANCELED");
     var basis = access.authorize(offer.applicationId(), canceling, true);
     if (!canceling && basis.actor().id() != basis.head().applicantId()) throw forbidden("해당 개발자만 거절할 수 있습니다.");
     return commands.run(basis.actor().id(), "SELECTION_" + decision, key, id, Offer.class, () -> {
         var current = rows.lockOffer(id);
         pending(current, basis);
         if (rows.decide(id, decision) != 1) throw conflict("응답 기한이 지났습니다.");
         if (canceling) {
             notifications.selectionCanceled(basis.head().applicantId(), id, current.applicationId());
         } else {
             notifications.selectionDeclined(basis.posting().ownerId(), id, current.applicationId(), current.postingId());
         }
         return offerView(basis, rows.offer(id));
     });
 }
 private void selectable(ReviewAccess.Basis b){if(!Set.of("OPEN","EXPIRED").contains(b.posting().status())||!b.head().status().equals("SUBMITTED"))throw conflict("현재 제출된 지원서와 모집 공고를 확인해 주세요.");}
 private void pending(ContractDraftMapper.OfferRow o,ReviewAccess.Basis b){if(!o.status().equals("PENDING")||!o.expiresAt().isAfter(b.posting().dbNow()))throw conflict("대기 중인 유효 선정 요청이 아닙니다.");}
 private ContractDraftMapper.OfferRow requiredOffer(long id){var o=rows.offer(id);if(o==null)throw ApiException.hidden();return o;}
 private Offer offerView(ReviewAccess.Basis b,ContractDraftMapper.OfferRow o){String status=o.status().equals("PENDING")&&!o.expiresAt().isAfter(b.posting().dbNow())?"EXPIRED":o.status();return new Offer(str(o.id()),str(o.postingId()),str(o.applicationId()),str(o.postingRevisionId()),str(o.applicationRevisionId()),status,o.expiresAt().atOffset(ZoneOffset.UTC),o.workspaceId()==null?null:str(o.workspaceId()),access.current(b)&&o.postingRevisionId()==b.posting().revisionId()&&o.applicationRevisionId()==b.head().revisionId(),b.head().rowVersion());}
 record Locked(ReviewAccess.Basis basis,ContractDraftMapper.Space space) {}
 Locked lock(long workspace,boolean ownerOnly,boolean write){var s=rows.space(workspace);if(s==null)throw ApiException.hidden();if(s.sourceInvitationId()!=null){var b=direct.authorize(s.sourceInvitationId(),ownerOnly,write);s=rows.lockSpace(workspace);if(rows.memberCount(workspace,b.actor().id())!=1)throw ApiException.hidden();return new Locked(b,s);}var o=requiredOffer(s.sourceOfferId());var b=access.authorize(o.applicationId(),ownerOnly,write);s=rows.lockSpace(workspace);if(rows.memberCount(workspace,b.actor().id())!=1||o.workspaceId()==null||o.workspaceId()!=workspace||!o.status().equals("ACCEPTED"))throw ApiException.hidden();return new Locked(b,s);}
 Locked workerLock(long workspace,long owner){var s=rows.space(workspace);if(s==null)return null;if(s.sourceInvitationId()!=null){var b=direct.worker(s.sourceInvitationId(),owner);return b==null||rows.memberCount(workspace,owner)!=1?null:new Locked(b,rows.lockSpace(workspace));}var o=requiredOffer(s.sourceOfferId());var b=access.worker(o.applicationId(),owner);if(b==null||rows.memberCount(workspace,owner)!=1||!o.status().equals("ACCEPTED"))return null;return new Locked(b,rows.lockSpace(workspace));}
 void current(Locked l,long epoch,Long appVersion,String p,String a){var b=l.basis();if(b.direct()!=null){if(!l.space().phase().equals("NEGOTIATING"))throw conflict("계약 협의 중에만 수정할 수 있습니다.");VersionGuard.matches(l.space().stateEpoch(),epoch);if(appVersion!=null||p!=null||a!=null)throw MatchingAccess.invalid("직접 초대 계약에는 공고·지원서 기준을 보내지 마세요.");return;}if(appVersion==null||p==null||a==null)throw MatchingAccess.invalid("최신 공고·지원서 기준을 보내 주세요.");if(!l.space().phase().equals("NEGOTIATING")||!b.posting().status().equals("MATCHED")||!b.head().status().equals("ACCEPTED"))throw conflict("계약 협의 중인 작업 공간에서만 초안을 수정할 수 있습니다.");VersionGuard.matches(l.space().stateEpoch(),epoch);access.require(b,appVersion,p,a);}
 public Draft create(long workspace,Create in,String key){var l=lock(workspace,true,true);if(l.basis().direct()!=null)throw conflict("직접 초대용 계약 초안 저장을 사용해 주세요.");var b=l.basis();return commands.run(b.actor().id(),"CONTRACT_DRAFT_CREATE",key,List.of(workspace,in),Draft.class,()->{current(l,in.expectedEpoch(),in.expectedApplicationVersion(),in.postingRevisionId(),in.applicationRevisionId());if(rows.latest(workspace)!=null)throw conflict("이미 계약 초안이 있습니다. 기존 초안을 확인해 주세요.");var terms=terms(b);rows.insertRevision(workspace,b.application().quoteAmountWon(),b.application().durationDays(),json.writeValueAsString(terms),hashes.canonical(terms));long revision=rows.lastId();for(var item:postings.items(b.posting().revisionId())){var value=base(b,item);rows.requirement(workspace,"POST_"+item.id());long requirement=rows.lastId();rows.item(workspace,revision,requirement,item.title(),value.text(),item.itemType().equals("FEATURE")?"FUNCTION":"QUALITY",value.scope(),json.writeValueAsString(value.details()));rows.origin(workspace,revision,requirement,item.id(),null,null,b.actor().id(),value.text());}
  var r=rows.revision(workspace,revision);var before=hashes.canonical(terms);String hash=snapshot(terms,rows.items(workspace,revision));if(rows.updateRevision(revision,r.rowVersion(),b.application().quoteAmountWon(),b.application().durationDays(),json.writeValueAsString(terms),hash)!=1)throw ReviewAccess.stale();advance(l);audit(b,workspace,revision,"CONTRACT_DRAFT_CREATED",Map.of("beforeHash",before,"afterHash",hash,"terms",terms));return view(lock(workspace,true,false),rows.revision(workspace,revision));});}
 public Draft latestInitial(long workspace){
  var l=lock(workspace,false,false);
  if(!l.space().phase().equals("NEGOTIATING"))return null;
  var r=rows.latest(workspace);
  if(r==null)return null;
  if(json.readTree(r.termsJson()).path("change").isObject())throw ApiException.hidden();
  return view(l,r);
 }
 public Draft get(long workspace,long revision){var l=lock(workspace,false,false);var r=rows.revision(workspace,revision);if(r==null)throw ApiException.hidden();if(json.readTree(r.termsJson()).path("change").isObject())throw conflict("변경 계약본은 연결된 제안 상세에서 확인해 주세요.");return view(l,r);}
 public Draft apply(long workspace,Apply in,String key){var l=lock(workspace,true,true);if(l.basis().direct()!=null)throw conflict("직접 초대 계약은 계약 항목 편집에서 보완해 주세요.");var b=l.basis();return commands.run(b.actor().id(),"CONTRACT_CLARIFICATIONS_APPLY",key,List.of(workspace,in),Draft.class,()->{current(l,in.expectedEpoch(),in.expectedApplicationVersion(),in.postingRevisionId(),in.applicationRevisionId());long revision=MatchingAccess.id(in.candidateRevisionId());var r=rows.revision(workspace,revision);if(r==null)throw ApiException.hidden();var latest=rows.latest(workspace);if(!r.status().equals("DRAFT")||latest==null||latest.id()!=r.id())throw conflict("현재 계약 초안만 수정할 수 있습니다.");VersionGuard.matches(r.rowVersion(),in.expectedDraftVersion());var old=json.readTree(r.termsJson());if(!basisIds(b,old))throw ReviewAccess.stale();
  var selected=new HashMap<Long,Chosen>();for(var selection:in.selections()){Long threadId=rows.replyThread(MatchingAccess.id(selection.replyId()));if(threadId==null)throw ApiException.hidden();var t=review.lockThread(threadId);if(t.applicationId()!=b.head().id())throw ApiException.hidden();var reply=review.latest(threadId);if(!access.threadCurrent(b,t)||!t.status().equals("ANSWERED")||reply==null||reply.id()!=MatchingAccess.id(selection.replyId()))throw ReviewAccess.stale();VersionGuard.matches(t.rowVersion(),selection.expectedThreadVersion());if(reply.answeredBy()!=b.head().applicantId())throw ReviewAccess.stale();if(selected.put(t.postingItemId(),new Chosen(t,reply,selection))!=null)throw MatchingAccess.invalid("같은 항목은 최신 답변 하나만 선택해 주세요.");}
  var original=postings.items(b.posting().revisionId());var existing=rows.items(workspace,revision);if(original.size()!=existing.size()||!original.stream().map(PostingMapper.ItemRow::id).collect(java.util.stream.Collectors.toSet()).containsAll(selected.keySet()))throw ReviewAccess.stale();long amount=b.application().quoteAmountWon();long days=b.application().durationDays();for(var chosen:selected.values()){amount=Math.addExact(amount,chosen.reply().additionalAmount());days=Math.addExact(days,chosen.reply().additionalDays());}if(amount>999999999999999L||days>Integer.MAX_VALUE)throw MatchingAccess.invalid("계약 금액 또는 기간의 저장 한도를 넘었습니다.");
  var originals=new HashMap<Long,PostingMapper.ItemRow>();original.forEach(x->originals.put(x.id(),x));for(var item:existing){var source=originals.get(item.postingItemId());if(source==null)throw ReviewAccess.stale();var value=base(b,source);var chosen=selected.get(item.postingItemId());Long thread=null,reply=null;String text=value.text(),scope=value.scope();var details=value.details();if(chosen!=null){thread=chosen.thread().id();reply=chosen.reply().id();text=chosen.selection().finalText();scope=chosen.selection().scopeType().name();if(source.scopeState().equals("EXCLUDED")&&scope.equals("INCLUDED"))throw MatchingAccess.invalid("공고에서 제외한 항목을 바로 포함할 수 없습니다. 공고 조건부터 다시 확인해 주세요.");details.put("additionalAmountWon",chosen.reply().additionalAmount());details.put("additionalDays",chosen.reply().additionalDays());details.put("selectedReplyId",str(reply));details.put("selectedThreadVersion",chosen.thread().rowVersion());}
   if(rows.replaceItem(workspace,revision,item.requirementId(),text,scope,json.writeValueAsString(details))!=1||rows.replaceOrigin(workspace,revision,item.requirementId(),thread,reply,b.actor().id(),text)!=1)throw ReviewAccess.stale();}
  agreements.deleteCriteria(revision);agreements.deletePayments(revision);agreements.clearSupplement(revision);var terms=terms(b);String hash=snapshot(terms,rows.items(workspace,revision));if(rows.updateRevision(revision,r.rowVersion(),amount,(int)days,json.writeValueAsString(terms),hash)!=1)throw ReviewAccess.stale();advance(l);audit(b,workspace,revision,"CONTRACT_CLARIFICATIONS_REPLACED",Map.of("beforeHash",r.snapshotHash(),"afterHash",hash,"previousItems",existing,"selected",in.selections(),"terms",terms,"totalAmountWon",amount,"durationDays",days));return view(lock(workspace,true,false),rows.revision(workspace,revision));});}
 private record Chosen(ReviewMapper.ThreadRow thread,ReviewMapper.ReplyRow reply,Selection selection) {}
 private record Value(String text,String scope,LinkedHashMap<String,Object> details) {}
 private Value base(ReviewAccess.Basis b,PostingMapper.ItemRow p){var answer=b.application().answers().stream().filter(x->x.itemId().equals(str(p.id()))).findFirst().orElseThrow(ReviewAccess::stale);String scope=p.scopeState().equals("EXCLUDED")||answer.state()==MatchingDtos.AnswerState.EXCLUDED?"EXCLUDED":p.knowledgeState().equals("KNOWN")&&answer.state()==MatchingDtos.AnswerState.INCLUDED?"INCLUDED":"DEFERRED";var d=new LinkedHashMap<String,Object>();d.put("postingItemId",str(p.id()));d.put("originalAnswerState",answer.state().name());d.put("audience",p.audience());d.put("knowledgeState",p.knowledgeState());d.put("originalAnswerText",answer.text());d.put("selectedReplyId",null);d.put("additionalAmountWon",0);d.put("additionalDays",0);return new Value(p.requirementText().isBlank()?p.title()+" (조건 미정)":p.requirementText(),scope,d);}
 private LinkedHashMap<String,Object> terms(ReviewAccess.Basis b){var t=new LinkedHashMap<String,Object>();t.put("basisFormat","proposal-contract-draft-v1");t.put("postingRevisionId",str(b.posting().revisionId()));t.put("applicationRevisionId",str(b.head().revisionId()));t.put("applicationVersion",b.head().rowVersion());t.put("applicationHash",b.application().snapshotHash());t.put("baseAmountWon",b.application().quoteAmountWon());t.put("baseDurationDays",b.application().durationDays());t.put("workPlan",b.application().workPlan());t.put("additionalCosts",b.application().additionalCosts());t.put("availableStartProposal",b.application().availableStartDate());return t;}
 boolean basisIds(ReviewAccess.Basis b,JsonNode t){if(b.direct()!=null)return direct.matches(b,t);return t.path("basisFormat").asText().equals("proposal-contract-draft-v1")&&t.path("postingRevisionId").asText().equals(str(b.posting().revisionId()))&&t.path("applicationRevisionId").asText().equals(str(b.head().revisionId()))&&t.path("applicationHash").asText().equals(b.application().snapshotHash());}
 String snapshot(Object terms,List<ContractDraftMapper.ItemRow> items){return hashes.canonical(Map.of("terms",terms,"items",items));}
 Draft view(Locked l,ContractDraftMapper.Revision r){var t=json.readTree(r.termsJson());var items=rows.items(l.space().id(),r.id());boolean current=l.basis().direct()!=null?direct.matches(l.basis(),t):access.current(l.basis())&&basisIds(l.basis(),t)&&t.path("applicationVersion").asLong(-1)==l.basis().head().rowVersion();var result=new ArrayList<Item>();for(var item:items){var d=json.readTree(item.detailsJson());if(item.replyId()!=null){var thread=review.thread(item.threadId());var latest=review.latest(item.threadId());current&=thread!=null&&access.threadCurrent(l.basis(),thread)&&thread.status().equals("ANSWERED")&&latest!=null&&latest.id()==item.replyId()&&thread.rowVersion()==d.path("selectedThreadVersion").asLong(-1);}result.add(new Item(str(item.requirementId()),item.postingItemId()==null?null:str(item.postingItemId()),item.name(),item.description(),item.scopeType(),d.path("originalAnswerState").asText(),item.threadId()==null?null:str(item.threadId()),item.replyId()==null?null:str(item.replyId()),d.path("additionalAmountWon").asLong(),d.path("additionalDays").asInt(),d.path("draftItemId").asText(null)));}
 return new Draft(str(l.space().id()),str(r.id()),r.status(),r.rowVersion(),l.space().stateEpoch(),t.has("postingRevisionId")?t.path("postingRevisionId").asText():null,t.has("applicationRevisionId")?t.path("applicationRevisionId").asText():null,t.path("applicationVersion").asLong(),current,t.path("baseAmountWon").asLong(),r.totalAmount(),t.path("baseDurationDays").asInt(),r.durationDays(),r.snapshotHash(),t,List.copyOf(result));}
 private void advance(Locked l){if(rows.advance(l.space().id(),l.space().stateEpoch())!=1)throw ReviewAccess.stale();}
 private void audit(ReviewAccess.Basis b,long space,long revision,String type,Object value){rows.audit(b.actor().id(),space,UUID.randomUUID().toString(),type,revision,json.writeValueAsString(value));}
 private static String str(long id){return Long.toString(id);}private static ApiException conflict(String message){return new ApiException(409,"STATE_CONFLICT",message);}private static ApiException forbidden(String message){return new ApiException(403,"ACTION_NOT_ALLOWED",message);}
}
