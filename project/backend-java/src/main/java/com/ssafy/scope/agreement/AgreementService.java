package com.ssafy.scope.agreement;
import java.time.*;import java.util.*;
import com.ssafy.scope.common.*;import com.ssafy.scope.draft.DraftHash;import com.ssafy.scope.matching.MatchingAccess;import com.ssafy.scope.review.ReviewAccess;
import com.ssafy.scope.notification.NotificationService;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Service;import org.springframework.transaction.annotation.*;
import tools.jackson.databind.JsonNode;import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.agreement.AgreementDtos.*;
@Service @Profile("db") @Transactional(isolation=Isolation.READ_COMMITTED)
public class AgreementService {
 private final ContractDraftService drafts;private final ContractDraftMapper rows;private final AgreementMapper agreements;private final IdempotentCommands commands;private final DraftHash hashes;private final JsonMapper json;
 private final NotificationService notifications;
 public AgreementService(ContractDraftService drafts,ContractDraftMapper rows,AgreementMapper agreements,IdempotentCommands commands,DraftHash hashes,JsonMapper json,NotificationService notifications){this.drafts=drafts;this.rows=rows;this.agreements=agreements;this.commands=commands;this.hashes=hashes;this.json=json;this.notifications=notifications;}
 public ContractDraftDtos.Draft supplement(long workspace,long revision,Supplement in,String key){var l=drafts.lock(workspace,true,true);var b=l.basis();return commands.run(b.actor().id(),"AGREEMENT_SUPPLEMENT",key,List.of(workspace,revision,in),ContractDraftDtos.Draft.class,()->{drafts.current(l,in.expectedEpoch(),in.expectedApplicationVersion(),in.postingRevisionId(),in.applicationRevisionId());var r=editable(l,revision,in.expectedDraftVersion());fresh(l,r);LocalDate start=in.startDate(),due=null;if(in.startMode()==StartMode.AGREED_START&&start!=null)throw invalid("착수일 협의 방식은 날짜를 비워 주세요.");if(in.startMode()==StartMode.FIXED_DATE){if(start==null)throw invalid("확정 착수일을 입력해 주세요.");date(start);try{due=start.plusDays(r.durationDays());date(due);}catch(DateTimeException ex){throw invalid("완료일이 저장 가능한 범위를 넘었습니다.");}}if(in.reviewStartRule()==ReviewStart.EXPLICIT_DATE){if(in.explicitReviewDate()==null)throw invalid("검수 시작일을 입력해 주세요.");date(in.explicitReviewDate());}else if(in.explicitReviewDate()!=null)throw invalid("지정일 검수 방식에서만 날짜를 입력해 주세요.");if(in.paymentDueDate()!=null)date(in.paymentDueDate());
  var items=rows.items(workspace,revision);var included=new HashSet<Long>();items.stream().filter(i->i.scopeType().equals("INCLUDED")).forEach(i->included.add(i.requirementId()));if(items.stream().anyMatch(i->i.scopeType().equals("DEFERRED")))throw invalid("미정 항목을 먼저 포함 또는 제외로 정리해 주세요.");if(included.isEmpty())throw invalid("계약에 포함할 항목이 하나 이상 필요합니다.");var covered=new HashSet<Long>();var unique=new HashSet<String>();for(var c:in.criteria()){long id=MatchingAccess.id(c.requirementId());if(!included.contains(id)||!unique.add(id+"\n"+c.method()+"\n"+c.expectedResult()+"\n"+c.inspectorType()))throw invalid("포함한 계약 항목의 검수 기준을 중복 없이 입력해 주세요.");covered.add(id);}if(!covered.equals(included))throw invalid("모든 포함 항목에 검수 방법과 예상 결과가 필요합니다.");
  agreements.deleteCriteria(revision);agreements.deletePayments(revision);for(int i=0;i<in.criteria().size();i++){var c=in.criteria().get(i);agreements.criterion(workspace,revision,MatchingAccess.id(c.requirementId()),"CR_"+(i+1),c.inspectorType().name(),c.method(),c.expectedResult(),json.writeValueAsString(Map.of("note",c.environmentNote())));}agreements.payment(workspace,revision,r.totalAmount(),in.paymentClause(),in.paymentDueDate());if(agreements.supplement(revision,in.taxType().name(),in.startMode().name(),start,due,in.reviewDays(),in.recheckDays(),in.reviewStartRule().name(),in.explicitReviewDate())!=1)throw ReviewAccess.stale();
  var terms=json.readTree(r.termsJson()).deepCopy();var business=new LinkedHashMap<String,Object>();business.put("paymentClause",in.paymentClause());business.put("additionalCosts",in.additionalCosts());business.put("sourceCodeClause",in.sourceCodeClause());business.put("defectSupportClause",in.defectSupportClause());business.put("cancellationClause",in.cancellationClause());((tools.jackson.databind.node.ObjectNode)terms).set("supplement",json.valueToTree(business));if(rows.updateRevision(revision,r.rowVersion(),r.totalAmount(),r.durationDays(),json.writeValueAsString(terms),r.snapshotHash())!=1)throw ReviewAccess.stale();String hash=hashes.canonical(snapshot(l,rows.revision(workspace,revision)));agreements.setHash(revision,hash);advance(l);audit(l,revision,"AGREEMENT_TERMS_COMPLETED",Map.of("beforeHash",r.snapshotHash(),"afterHash",hash));return drafts.get(workspace,revision);});}
 private ContractDraftMapper.Revision editable(ContractDraftService.Locked l,long id,long version){var r=rows.revision(l.space().id(),id);if(r==null)throw ApiException.hidden();var latest=rows.latest(l.space().id());if(!r.status().equals("DRAFT")||latest==null||latest.id()!=id)throw conflict("현재 계약 초안만 수정할 수 있습니다.");VersionGuard.matches(r.rowVersion(),version);return r;}
 private void fresh(ContractDraftService.Locked l,ContractDraftMapper.Revision r){if(!drafts.view(l,r).basisCurrent())throw ReviewAccess.stale();long amount=l.basis().direct()==null?l.basis().application().quoteAmountWon():json.readTree(r.termsJson()).path("baseAmountWon").asLong();long days=l.basis().direct()==null?l.basis().application().durationDays():json.readTree(r.termsJson()).path("baseDurationDays").asLong();for(var i:rows.items(l.space().id(),r.id())){var d=json.readTree(i.detailsJson());amount=Math.addExact(amount,d.path("additionalAmountWon").asLong());days=Math.addExact(days,d.path("additionalDays").asLong());}if(amount!=r.totalAmount()||days!=r.durationDays())throw conflict("선택한 최신 조건의 금액·기간을 다시 확인해 주세요.");}
 public View create(long workspace,CreateProposal in,String key){var l=drafts.lock(workspace,true,true);return commands.run(l.basis().actor().id(),"AGREEMENT_PROPOSAL_CREATE",key,List.of(workspace,in),View.class,()->{negotiating(l);VersionGuard.matches(l.space().stateEpoch(),in.expectedEpoch());var r=editable(l,MatchingAccess.id(in.candidateRevisionId()),in.expectedDraftVersion());fresh(l,r);complete(r);var content=snapshot(l,r);String hash=hashes.canonical(content);if(!hash.equals(r.snapshotHash())||!hash.equals(in.expectedPreviewHash()))throw ReviewAccess.stale();if(agreements.forRevision(r.id())!=null)throw conflict("이 초안의 제출 준비가 이미 있습니다. 제안 상세를 확인해 주세요.");agreements.create(workspace,r.id(),l.basis().clientId(),l.basis().developerId());return view(l,agreements.proposal(agreements.lastId()),false);});}
 public View submit(long id, Submit in, String key) {
     var proposal = required(id);
     var locked = drafts.lock(proposal.workspaceId(), true, true);
     var basis = locked.basis();
     if (basis.actor().id() != proposal.proposerId()) throw ApiException.hidden();
     return commands.run(basis.actor().id(), "AGREEMENT_SUBMIT", key, List.of(id, in), View.class, () -> {
         negotiating(locked);
         VersionGuard.matches(locked.space().stateEpoch(), in.expectedEpoch());
         var current = agreements.lockProposal(id);
         if (!current.status().equals("DRAFT") || !Long.toString(current.candidateRevisionId()).equals(in.expectedCandidateRevisionId()))
             throw conflict("현재 제출 준비 중인 전체 계약안을 확인해 주세요.");
         var revision = editable(locked, current.candidateRevisionId(), in.expectedCandidateRowVersion());
         fresh(locked, revision);
         complete(revision);
         String hash = hashes.canonical(snapshot(locked, revision));
         if (!hash.equals(revision.snapshotHash()) || !hash.equals(in.expectedPreviewHash())) throw ReviewAccess.stale();
         var expires = in.expiresAt().withOffsetSameInstant(ZoneOffset.UTC).toLocalDateTime();
         if (expires.getYear() > 9999 || !expires.isAfter(basis.dbNow()))
             throw invalid("미래의 저장 가능한 동의 기한을 입력해 주세요.");
         long workspace = locked.space().id();
         if (agreements.freeze(revision.id(), revision.rowVersion()) != 1
                 || agreements.submit(id, hash, locked.space().stateEpoch() + 1, expires) != 1)
             throw ReviewAccess.stale();
         agreements.decide(workspace, id, basis.actor().id(), "SUBMIT", hash);
         advance(locked);
         audit(locked, revision.id(), "AGREEMENT_SUBMITTED", Map.of("proposalId", id, "snapshotHash", hash));
         if (basis.direct() == null) {
             notifications.initialAgreementSubmitted(current.responderId(), id, "APPLICATION", basis.head().id());
         } else {
             notifications.initialAgreementSubmitted(current.responderId(), id, "DIRECT_INVITATION", basis.direct().invitationId());
         }
         return view(drafts.lock(workspace, true, false), agreements.proposal(id), false);
     });
 }
 public View get(long id){var p=required(id);var l=drafts.lock(p.workspaceId(),false,false);return view(l,agreements.lockProposal(id),true);}
 public Page list(long workspace,Long cursor,int limit){var l=drafts.lock(workspace,false,false);MatchingAccess.page(cursor,limit);var found=agreements.proposals(workspace,cursor,limit+1);var result=found.stream().limit(limit).map(p->view(l,p,true)).toList();return new Page(result,found.size()>limit?result.getLast().proposalId():null);}
 // Confirmation and grant changes take the same workspace lock first.
 // A prior revocation must never be undone by accepting a pending contract.
 void retainLinkedDocuments(long workspace, long revision) {
     var linked = agreements.lockLinkedDocuments(workspace, revision);
     if (linked.isEmpty()) return;
     if (agreements.otherActiveGrant(workspace, revision) != null) {
         throw conflict("다른 프로젝트에도 공유된 자료입니다. 다른 공유를 해제한 뒤 다시 동의해 주세요.");
     }
     for (var document : linked) {
         if (!document.shared() || !document.originalHash().equals(document.linkedHash())) {
             throw conflict("계약 근거 문서의 공유 상태나 원본이 달라졌습니다. 자료를 확인한 뒤 다시 동의해 주세요.");
         }
     }
     agreements.retainLinkedDocuments(workspace, revision);
 }

 public View decide(long id, Decision in, String action, String key) {
     var proposal = required(id);
     long workspace = proposal.workspaceId();
     boolean withdrawing = action.equals("WITHDRAW");
     var locked = drafts.lock(workspace, withdrawing, true);
     var basis = locked.basis();
     long actor = basis.actor().id();
     if (actor != (withdrawing ? proposal.proposerId() : proposal.responderId()))
         throw new ApiException(403, "ACTION_NOT_ALLOWED", "해당 계약안의 상대방만 응답하고 제출자만 철회할 수 있습니다.");
     return commands.run(actor, "AGREEMENT_" + action, key, List.of(id, AgreementDtos.fingerprint(in, action)), View.class, () -> {
         var current = agreements.lockProposal(id);
         VersionGuard.matches(locked.space().stateEpoch(), in.expectedEpoch());
         if (!current.status().equals("PENDING") || !Objects.equals(current.snapshotHash(), in.snapshotHash()))
             throw conflict("현재 대기 중인 동일 계약본을 확인해 주세요.");
         var revision = rows.revision(workspace, current.candidateRevisionId());
         if (!valid(locked, current, revision)) throw ReviewAccess.stale();
         var receipts = agreements.decisions(id);
         if (receipts.size() != 1 || receipts.getFirst().actorId() != current.proposerId()
                 || !receipts.getFirst().action().equals("SUBMIT") || !receipts.getFirst().snapshotHash().equals(in.snapshotHash()))
             throw conflict("제출자의 동일 계약본 동의 기록을 확인할 수 없습니다.");

         agreements.decide(workspace, id, actor, action, in.snapshotHash());
         boolean accepted = action.equals("ACCEPT");
         String terminal = accepted ? "APPROVED" : withdrawing ? "WITHDRAWN" : "REJECTED";
         if (agreements.terminal(id, terminal) != 1) throw ReviewAccess.stale();
         if (accepted) {
             if (agreements.confirm(revision.id(), workspace, in.snapshotHash()) != 1
                     || agreements.developing(workspace, revision.id(), locked.space().stateEpoch()) != 1)
                 throw ReviewAccess.stale();
             retainLinkedDocuments(workspace, revision.id());
             if (basis.direct() == null && agreements.closeUnselected(basis.posting().id(), basis.head().id()) > 0) {
                 notifications.applicationsNotSelected(basis.posting().id());
             }
             notifications.initialAgreementConfirmed(current.proposerId(), id, workspace);
         } else {
             advance(locked);
             String targetKind = basis.direct() == null ? "APPLICATION" : "DIRECT_INVITATION";
             long targetId = basis.direct() == null ? basis.head().id() : basis.direct().invitationId();
             if (withdrawing) {
                 notifications.initialAgreementWithdrawn(current.responderId(), id, workspace, targetKind, targetId);
             } else {
                 notifications.initialAgreementRejected(current.proposerId(), id, workspace, targetKind, targetId);
             }
         }
         audit(locked, revision.id(), "AGREEMENT_" + terminal,
                 Map.of("proposalId", id, "snapshotHash", in.snapshotHash(), "actorId", actor));
         return view(drafts.lock(workspace, false, false), agreements.proposal(id), false);
     });
 }
 public ContractDraftDtos.Draft copy(long workspace,long revision,ContractDraftDtos.Create in,String key){var l=drafts.lock(workspace,true,true);return commands.run(l.basis().actor().id(),"AGREEMENT_NEW_DRAFT",key,List.of(workspace,revision,in),ContractDraftDtos.Draft.class,()->{drafts.current(l,in.expectedEpoch(),in.expectedApplicationVersion(),in.postingRevisionId(),in.applicationRevisionId());var old=rows.revision(workspace,revision);var latest=rows.latest(workspace);if(old==null)throw ApiException.hidden();if(latest==null||latest.id()!=revision||!old.status().equals("FROZEN"))throw conflict("가장 최근에 제출한 계약본에서 새 초안을 작성해 주세요.");var terms=json.readTree(old.termsJson()).deepCopy();((tools.jackson.databind.node.ObjectNode)terms).remove("supplement");agreements.stalePending(workspace);agreements.cloneDraft(workspace,old.revisionNo()+1,old.totalAmount(),old.durationDays(),json.writeValueAsString(terms),old.snapshotHash());long next=agreements.lastId();for(var item:rows.items(workspace,revision)){String kind=item.kind();rows.item(workspace,next,item.requirementId(),item.name(),item.description(),kind,item.scopeType(),item.detailsJson());rows.origin(workspace,next,item.requirementId(),item.postingItemId(),item.threadId(),item.replyId(),l.basis().actor().id(),item.finalText());}agreements.setHash(next,drafts.snapshot(terms,rows.items(workspace,next)));advance(l);audit(l,next,"AGREEMENT_NEW_DRAFT",Map.of("sourceRevisionId",revision,"revisionId",next));return drafts.get(workspace,next);});}
 public Confirmed confirmed(long workspace){return confirmed(drafts.lock(workspace,false,false));}
 public Versions versions(long workspace,Long cursor,int limit) {
     drafts.lock(workspace,false,false);
     MatchingAccess.page(cursor,limit);
     Long current=agreements.confirmedRevision(workspace);
     var found=agreements.versions(workspace,cursor,limit+1);
     var items=found.stream().limit(limit).map(row -> new Version(Long.toString(row.id()),row.versionNo(),
             row.snapshotHash(),row.confirmedAt().atOffset(ZoneOffset.UTC),row.amountWon(),row.durationDays())).toList();
     return new Versions(Long.toString(workspace),current==null ? null : current.toString(),items,
             found.size()>limit ? Integer.toString(items.getLast().versionNo()) : null);
 }

 public Confirmed version(long workspace,int versionNo) {
     var locked=drafts.lock(workspace,false,false);
     if(versionNo<1) throw MatchingAccess.invalid("계약 버전은 1 이상이어야 합니다.");
     return confirmed(locked,agreements.versionId(workspace,versionNo));
 }

 Confirmed confirmed(ContractDraftService.Locked locked) {
     return confirmed(locked,agreements.confirmedRevision(locked.space().id()));
 }

 private Confirmed confirmed(ContractDraftService.Locked locked,Long id) {
     long workspace=locked.space().id();
     if(id==null) throw ApiException.hidden();
     var revision=rows.revision(workspace,id);
     if(revision==null || !"CONFIRMED".equals(revision.status()))
         throw conflict("확정 계약본의 저장 내용을 확인할 수 없습니다.");
     var terms=agreements.terms(id);
     var proposal=agreements.forRevision(id);
     var content=snapshot(locked,revision);
     if(proposal==null || proposal.workspaceId()!=workspace || !"APPROVED".equals(proposal.status())
             || !hashes.canonical(content).equals(revision.snapshotHash())
             || !revision.snapshotHash().equals(proposal.snapshotHash()))
         throw conflict("확정 계약본의 저장 내용을 확인할 수 없습니다.");
     var records=receipts(proposal.id());
     if(records.size()!=2 || records.stream().anyMatch(x -> !revision.snapshotHash().equals(x.snapshotHash()))
             || records.stream().noneMatch(x -> x.action().equals("SUBMIT") && x.actorId().equals(Long.toString(proposal.proposerId())))
             || records.stream().noneMatch(x -> x.action().equals("ACCEPT") && x.actorId().equals(Long.toString(proposal.responderId()))))
         throw conflict("동일 계약본의 양측 동의 기록을 확인할 수 없습니다.");
     return new Confirmed(Long.toString(workspace),Long.toString(id),terms.versionNo(),revision.snapshotHash(),
             terms.confirmedAt().atOffset(ZoneOffset.UTC),content,records);
 }
 private View view(ContractDraftService.Locked l,AgreementMapper.Proposal p,boolean refresh){var r=rows.revision(l.space().id(),p.candidateRevisionId());if(r==null)throw ApiException.hidden();var content=snapshot(l,r);String hash=hashes.canonical(content);boolean valid=p.status().equals("DRAFT")?drafts.view(l,r).basisCurrent()&&r.status().equals("DRAFT"):p.status().equals("APPROVED")?hash.equals(p.snapshotHash())&&r.status().equals("CONFIRMED"):valid(l,p,r);String status=p.status();if(refresh&&status.equals("PENDING")&&!valid){agreements.terminal(p.id(),"STALE");status="STALE";audit(l,r.id(),"AGREEMENT_CONSENT_STALE",Map.of("proposalId",p.id(),"snapshotHash",p.snapshotHash()));}return new View(Long.toString(p.id()),Long.toString(p.workspaceId()),Long.toString(p.candidateRevisionId()),status,Long.toString(p.proposerId()),Long.toString(p.responderId()),p.status().equals("DRAFT")?hash:p.snapshotHash(),r.rowVersion(),l.space().stateEpoch(),valid,status.equals("PENDING")&&valid&&l.basis().actor().id()==p.responderId(),p.expiresAt()==null?null:p.expiresAt().atOffset(ZoneOffset.UTC),content,receipts(p.id()));}
 private boolean valid(ContractDraftService.Locked l,AgreementMapper.Proposal p,ContractDraftMapper.Revision r){try{if(!l.space().phase().equals("NEGOTIATING")||r==null||!r.status().equals("FROZEN")||p.guardEpoch()==null||p.guardEpoch()!=l.space().stateEpoch()||p.expiresAt()==null||!p.expiresAt().isAfter(l.basis().dbNow()))return false;var latest=rows.latest(l.space().id());if(latest==null||latest.id()!=r.id())return false;fresh(l,r);complete(r);return p.snapshotHash()!=null&&p.snapshotHash().equals(r.snapshotHash())&&p.snapshotHash().equals(hashes.canonical(snapshot(l,r)));}catch(ApiException ex){return false;}}
 private void complete(ContractDraftMapper.Revision r){var t=agreements.terms(r.id());var term=json.readTree(r.termsJson());if(!term.path("supplement").isObject()||t.taxType().equals("UNDECIDED")||t.reviewDays()==null||t.recheckDays()==null||agreements.criteria(r.id()).isEmpty()||agreements.payments(r.id()).size()!=1||agreements.payments(r.id()).getFirst().amount()!=r.totalAmount()||rows.items(r.workspaceId(),r.id()).stream().anyMatch(i->i.scopeType().equals("DEFERRED")))throw conflict("계약 조건과 모든 포함 항목의 검수 기준을 먼저 보완해 주세요.");}
 JsonNode snapshot(ContractDraftService.Locked l,ContractDraftMapper.Revision r){var t=json.convertValue(agreements.terms(r.id()),Map.class);t.remove("id");t.remove("versionNo");t.remove("confirmedAt");var content=new LinkedHashMap<String,Object>();content.put("format","agreement-snapshot-v1");content.put("workspaceId",Long.toString(l.space().id()));content.put("revisionId",Long.toString(r.id()));content.put("parties",Map.of("clientId",Long.toString(l.basis().clientId()),"developerId",Long.toString(l.basis().developerId())));content.put("amountWon",r.totalAmount());content.put("durationDays",r.durationDays());content.put("terms",json.readTree(r.termsJson()));content.put("scheduleAndReview",t);content.put("items",rows.items(l.space().id(),r.id()));content.put("criteria",agreements.criteria(r.id()));content.put("payments",agreements.payments(r.id()));return json.valueToTree(content);}
 private List<Receipt> receipts(long id){return agreements.decisions(id).stream().map(d->new Receipt(Long.toString(d.actorId()),d.action(),d.snapshotHash(),d.createdAt().atOffset(ZoneOffset.UTC))).toList();}
 private AgreementMapper.Proposal required(long id){var p=agreements.proposal(id);if(p==null)throw ApiException.hidden();return p;}
 private void negotiating(ContractDraftService.Locked l){if(!l.space().phase().equals("NEGOTIATING"))throw conflict("계약 협의 중인 작업 공간에서만 실행할 수 있습니다.");}
 private void advance(ContractDraftService.Locked l){if(rows.advance(l.space().id(),l.space().stateEpoch())!=1)throw ReviewAccess.stale();}
 private void audit(ContractDraftService.Locked l,long revision,String type,Object detail){rows.audit(l.basis().actor().id(),l.space().id(),UUID.randomUUID().toString(),type,revision,json.writeValueAsString(detail));}
 private static void date(LocalDate date){if(date.getYear()<1000||date.getYear()>9999)throw invalid("저장 가능한 날짜를 입력해 주세요.");}
 private static ApiException invalid(String m){return MatchingAccess.invalid(m);}private static ApiException conflict(String m){return new ApiException(409,"STATE_CONFLICT",m);}
}
