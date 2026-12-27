package com.ssafy.scope.workspace;

import java.nio.charset.StandardCharsets;
import java.time.*;
import java.util.*;
import com.ssafy.scope.auth.*;
import com.ssafy.scope.common.*;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.*;
import static com.ssafy.scope.workspace.DashboardDtos.*;

@Service @Profile("db")
@Transactional(readOnly=true,isolation=Isolation.REPEATABLE_READ)
public class DashboardService {
    private static final Set<String> PHASES=Set.of("ALL","NEGOTIATING","NEGOTIATION_CLOSED","DEVELOPING","REVIEWING","REVIEW_ACCEPTED","CLOSED_NORMAL","CLOSED_EARLY");
    private final MemberMapper members;
    private final DashboardMapper rows;
    public DashboardService(MemberMapper members,DashboardMapper rows){this.members=members;this.rows=rows;}
    private Member actor(){
        var session = SessionActor.current();
        return checkedActor(session, members.findPublic(session.memberId()));
    }
    private Member checkedActor(SessionActor session, Member m) {
        if(m==null||m.authVersion()!=session.authVersion()||!m.accountType().equals(session.accountType())||!Set.of("ACTIVE","RESTRICTED").contains(m.status()))throw ApiException.unauthorized();
        if(!m.accountType().equals("USER"))throw ApiException.hidden();return m;
    }
    @Transactional(isolation=Isolation.READ_COMMITTED)
    public ArchiveState setArchive(long workspaceId, boolean archived) {
        var session = SessionActor.current();
        var member = checkedActor(session, members.lock(session.memberId()));
        Boolean previous = rows.lockArchive(workspaceId, member.id());
        if (previous == null) throw ApiException.hidden();
        // Repeating a PUT must preserve the original archive timestamp.
        if (previous != archived && rows.setArchive(workspaceId, member.id(), archived) != 1) {
            throw ApiException.hidden();
        }
        return new ArchiveState(Long.toString(workspaceId), archived);
    }

    public Projects projects(String side, String phase, String archive, Long workspaceId, Long cursor, int limit) {
        var actor = actor();
        side(side);
        page(limit);
        if (!PHASES.contains(phase) || !Set.of("ALL", "EXCLUDE", "ONLY").contains(archive)
                || workspaceId != null && workspaceId <= 0 || cursor != null && cursor <= 0) throw invalid();
        var now = rows.now();
        var found = rows.projects(actor.id(), side, phase, archive, workspaceId, cursor, limit + 1);
        var result = new ArrayList<Project>();
        for(var h:found.stream().limit(limit).toList()){
            var tasks=projectTasks(h,actor,now);Action next=tasks.myTasks().isEmpty()?(tasks.waitingForOther().isEmpty()?null:tasks.waitingForOther().getFirst()):tasks.myTasks().getFirst();
            if(closed(h))next=new Action("VIEW_HISTORY","완료·종료 이력 보기",h.side(),h.phase().equals("CLOSED_NORMAL")?"COMPLETION":"WORKSPACE",str(h.id()),h.phase().equals("CLOSED_NORMAL")?workspace(h.id())+"/completion":workspace(h.id()),true,null,false,null);
            result.add(new Project(str(h.id()),h.title(),h.entryRoute(),h.side(),h.phase(),h.epoch(),h.archived(),str(h.counterpartId()),h.counterpartNickname(),str(h.revisionId()),h.contractVersion(),h.amount(),h.durationDays(),str(h.deliveryId()),next,tasks.contractEntry()));
        }
        return new Projects(List.copyOf(result),found.size()>limit?result.getLast().workspaceId():null,time(now));
    }
    public Tasks tasks(String side,Long workspaceId,String cursor,int limit){
        var actor=actor();side(side);page(limit);if(workspaceId!=null&&(workspaceId<=0||rows.head(actor.id(),workspaceId)==null))throw ApiException.hidden();
        var now=rows.now();var after=decode(cursor);var found=rows.feed(actor.id(),side,workspaceId,now,after==null?null:after.created(),after==null?null:after.kind(),after==null?null:after.id(),limit+1);
        var groups=new ArrayList<TaskGroup>();
        for(var f:found.stream().limit(limit).toList()){
            if(f.kind().equals("WORKSPACE")){var h=rows.head(actor.id(),f.id());if(h!=null)groups.add(projectTasks(h,actor,now));}
            else if (f.kind().equals("APPLICATION")) {
                var application = rows.pendingApplication(f.id(), actor.id(), now);
                if (application != null) groups.add(pendingApplication(application, actor.id()));
            }
            else {var r=f.kind().equals("INVITATION")?rows.invitation(f.id(),actor.id()):rows.offer(f.id(),actor.id());if(r!=null)groups.add(response(r,actor,now));}
        }
        String next=found.size()>limit?encode(found.get(limit-1)):null;
        return new Tasks(List.copyOf(groups),next,groups.stream().mapToInt(g->g.myTasks().size()).sum(),groups.stream().mapToInt(g->g.waitingForOther().size()).sum(),time(now));
    }
    static TaskGroup pendingApplication(DashboardMapper.ApplicationResponse application, long actorId) {
        boolean client = actorId == application.clientId();
        boolean mine = application.needsReply() ? !client : client;
        var action = application.needsReply()
            ? new Action("ANSWER_CLARIFICATION", client ? "개발자의 답변을 기다리고 있어요" : "의뢰인 질문에 답변하기",
                "DEVELOPER", "APPLICATION", str(application.id()), "/api/v1/applications/" + application.id(),
                mine, null, false, null)
            : new Action("REVIEW_APPLICATION", client ? "들어온 지원서 검토하기" : "의뢰인이 지원서를 검토 중이에요",
            "CLIENT", "POSTING", str(application.postingId()), "/api/v1/applications/" + application.id(),
            client, null, false, null);
        return new TaskGroup("APPLICATION", str(application.id()), null, application.title(),
            client ? "CLIENT" : "DEVELOPER", "RESPONSE_PENDING", mine ? List.of(action) : List.of(),
            mine ? List.of() : List.of(action), List.of(), null);
    }
    private TaskGroup response(DashboardMapper.Response r,Member actor,LocalDateTime now){
        String side=actor.id()==r.clientId()?"CLIENT":"DEVELOPER";
        String code=r.kind().equals("DIRECT")?"RESPOND_DIRECT_INVITATION":r.kind().equals("SUPPORT")?"SUBMIT_APPLICATION":"RESPOND_SELECTION_OFFER";
        String label=r.kind().equals("DIRECT")?"직접 초대에 응답하기":r.kind().equals("SUPPORT")?"지원 요청을 확인하고 지원서 작성하기":"선정 요청에 응답하기";
        String type=r.kind().equals("SELECTION_OFFER")?"SELECTION_OFFER":r.kind().equals("DIRECT")?"DIRECT_INVITATION":"SUPPORT_INVITATION";
        boolean mine=side.equals("DEVELOPER");String blocked=actor.status().equals("ACTIVE")?null:"계정 제한 상태를 확인해 주세요.";
        var action=new Action(code,mine?label:"개발자 응답 대기","DEVELOPER",type,str(r.id()),r.detailApi(),mine&&blocked==null,time(r.expiresAt()),!r.expiresAt().isAfter(now),mine?blocked:null);
        return new TaskGroup(type,str(r.id()),null,r.title(),side,"RESPONSE_PENDING",mine?List.of(action):List.of(),mine?List.of():List.of(action),blocked==null?List.of():List.of(blocked),null);
    }
    private TaskGroup projectTasks(DashboardMapper.Head h,Member actor,LocalDateTime now){
        var mine=new ArrayList<Action>();var waiting=new ArrayList<Action>();var notices=new ArrayList<String>();
        String blocked=!actor.status().equals("ACTIVE")?"계정 제한 상태를 확인해 주세요.":!h.counterpartStatus().equals("ACTIVE")?"상대방 계정 상태를 확인해 주세요.":null;
        boolean canContinue = h.revisionId()!=null && actor.canContinueExistingTrade()
                && Set.of("ACTIVE", "RESTRICTED").contains(h.counterpartStatus());
        String workBlocked = canContinue ? null : blocked;
        if(blocked!=null)notices.add(blocked);
        if(closed(h))return group(h,mine,waiting,notices);
        // Detail links are read-only. Each command still validates current versions and consent independently.
        var proposals=rows.proposals(h.id());var p=proposals.stream().filter(DashboardMapper.Proposal::latest).findFirst().orElse(null);
        boolean proposalOwnsNext=false;
        if(p!=null){
            String proposer=p.proposerId()==h.clientId()?"CLIENT":"DEVELOPER";
            if(p.status().equals("PENDING")){
                boolean valid=p.basisCurrent()&&p.guardEpoch()!=null&&p.guardEpoch()==h.epoch()&&p.revisionStatus().equals("FROZEN")&&p.expiresAt()!=null&&p.expiresAt().isAfter(now);
                String responsible=valid?(p.responderId()==h.clientId()?"CLIENT":"DEVELOPER"):proposer;
                String code=valid?(p.kind().equals("INITIAL")?"REVIEW_CONTRACT":"REVIEW_CHANGE"):"REVISE_EXPIRED_OR_STALE_PROPOSAL";
                String label=valid?(p.kind().equals("INITIAL")?"계약 내용을 확인하고 응답하기":"변경 금액·기간을 확인하고 응답하기"):"기한이 지났거나 조건이 바뀐 계약안 다시 협의하기";
                add(h,now,blocked,mine,waiting,code,label,responsible,"PROPOSAL",p.id(),"/api/v1/proposals/"+p.id(),p.expiresAt());proposalOwnsNext=true;
                if(!valid)notices.add("이 계약안은 이전 동의로 확정할 수 없습니다.");
            }else if(p.basisCurrent()){
                add(h,now,blocked,mine,waiting,p.kind().equals("INITIAL")?"PREPARE_CONTRACT":"PREPARE_CHANGE","계약 조건을 보완하고 제출하기",proposer,"PROPOSAL",p.id(),"/api/v1/proposals/"+p.id(),null);proposalOwnsNext=true;
            }
        }
        if(h.phase().equals("NEGOTIATING")&&!proposalOwnsNext){
            String detail=h.latestRevisionId()==null?workspace(h.id()):workspace(h.id())+"/revisions/"+h.latestRevisionId();
            add(h,now,blocked,mine,waiting,"PREPARE_CONTRACT",h.latestRevisionId()==null?"계약 초안 작성하기":"계약 조건을 보완하고 다시 제출하기","CLIENT",h.latestRevisionId()==null?"WORKSPACE":"CONTRACT_DRAFT",h.latestRevisionId()==null?h.id():h.latestRevisionId(),detail,null);
        }
        var requests = Set.of("DEVELOPING","REVIEWING","REVIEW_ACCEPTED").contains(h.phase())
                ? rows.requests(h.id(),h.revisionId()) : List.<DashboardMapper.Request>of();
        for(var r:requests){
            if(r.originInspectionId()!=null)continue;
            String detail="/api/v1/work-requests/"+r.id();
            if("CORRECTION".equals(r.kind())){
                boolean waitingForClient="AWAITING_CHECK".equals(r.status());
                String label = switch (r.status()) {
                    case "AWAITING_CHECK" -> "보완 결과 확인하기";
                    case "IN_PROGRESS" -> "보완 작업 중 · 결과 등록하기";
                    default -> "보완 작업 시작 또는 결과 등록하기";
                };
                add(h,now,workBlocked,mine,waiting,"DISCUSS_REQUEST",
                        label,waitingForClient?"CLIENT":"DEVELOPER",
                        "WORK_REQUEST",r.id(),detail,null);
            }else if(h.phase().equals("DEVELOPING")&&!proposalOwnsNext&&Set.of("WAITING","DISCUSSING").contains(r.status())){
                add(h,now,blocked,mine,waiting,"DISCUSS_REQUEST",
                        "QUESTION".equals(r.kind())?"질문 확인하기":"추가 요청을 확인하고 조건 제안하기",
                        "DEVELOPER","WORK_REQUEST",r.id(),detail,null);
            }
        }
        if(h.phase().equals("DEVELOPING")){
            if(!proposalOwnsNext || (blocked!=null && canContinue)){
                boolean correction=requests.stream().anyMatch(r->r.originInspectionId()!=null&&r.status().equals("WAITING"));
                boolean submitted = h.deliveryId()!=null && "SUBMITTED".equals(h.latestDeliveryStatus()) && h.inspectionId()==null;
                String code = h.latestDeliveryId()!=null && "DRAFT".equals(h.latestDeliveryStatus()) ? "FINISH_DELIVERY"
                        : submitted ? (h.reviewReady() ? "REQUEST_REVIEW" : "FINISH_DELIVERY")
                        : correction ? "REDELIVER" : "DEVELOP_AND_DELIVER";
                String label=switch(code){case "FINISH_DELIVERY"->submitted?"필수 자체 확인을 보완해 새 납품본 제출하기":"작성 중인 납품본을 마무리하고 제출하기";case "REQUEST_REVIEW"->"제출한 납품본으로 검수 요청하기";case "REDELIVER"->"수정 요청을 반영해 다시 납품하기";default->"최종 계약에 맞게 개발하고 납품하기";};
                boolean deliveryTarget=h.latestDeliveryId()!=null&&!code.equals("REDELIVER");long id=deliveryTarget?h.latestDeliveryId():h.id();
                add(h,now,workBlocked,mine,waiting,code,label,"DEVELOPER",deliveryTarget?"DELIVERY":"WORKSPACE",id,deliveryTarget?"/api/v1/deliveries/"+id:workspace(id),h.deliveryDue());
            }
        }
        if(h.needsAccess() && (h.phase().equals("DEVELOPING") || h.phase().equals("REVIEWING")))
            add(h,now,workBlocked,mine,waiting,"CONFIRM_DELIVERY_ACCESS","납품 사이트에 접속하고 접근 확인하기","CLIENT","DELIVERY",h.deliveryId(),"/api/v1/deliveries/"+h.deliveryId(),null);
        if(h.phase().equals("REVIEWING")&&h.inspectionId()!=null&&"OPEN".equals(h.inspectionStatus())){
            var helps=rows.helps(h.id(),h.inspectionId());
            for(var help:helps)add(h,now,workBlocked,mine,waiting,help.status().equals("OPEN")?"PROVIDE_REVIEW_HELP":"RECHECK_AFTER_HELP",help.status().equals("OPEN")?"확인 어려움에 대한 설명·증빙 보완하기":"개발자가 보완한 안내로 다시 확인하기",help.status().equals("OPEN")?"DEVELOPER":"CLIENT","INSPECTION_HELP",help.id(),"/api/v1/inspection-help/"+help.id(),h.reviewDeadline());
            if(helps.isEmpty()||helps.stream().anyMatch(x->x.status().equals("ANSWERED"))){
                boolean ready = h.reviewPassed() && !h.needsAccess() && helps.stream().noneMatch(x -> x.status().equals("OPEN"));
                String code=h.reviewFailed()?"REQUEST_CORRECTION":ready?"ACCEPT_INSPECTION":"INSPECT_DELIVERY";
                String label=h.reviewFailed()?"문제 항목을 확인하고 수정 요청하기":ready?"확인한 결과를 검토하고 검수 완료하기":"확인 방법·예상 결과를 따라 검수하기";
                add(h,now,workBlocked,mine,waiting,code,label,"CLIENT","INSPECTION",h.inspectionId(),"/api/v1/inspections/"+h.inspectionId(),h.reviewDeadline());
            }
        }
        if(h.phase().equals("REVIEW_ACCEPTED")){
            var f=rows.finance(h.id(),h.revisionId(),h.deliveryId(),h.inspectionId(),h.developerId());
            String code,label,side="CLIENT",type="WORKSPACE",api=workspace(h.id());long id=h.id();
            if(f==null){code="START_SETTLEMENT";label="최종 계약 금액으로 정산 시작하기";}
            else{
                type="SETTLEMENT";id=f.id();api="/api/v1/settlements/"+id;
                if(f.status().equals("COMPLETE")){code="COMPLETE_PROJECT";label="계약·검수·지급 이력을 확인하고 프로젝트 완료하기";}
                else if(f.pending()>0&&f.pendingPaymentId()!=null){code="CONFIRM_RECEIPT";label="의뢰인의 지급 기록을 확인하고 수령 응답하기";side="DEVELOPER";}
                else if(f.disputes()>0){code="CORRECT_PAYMENT";label="개발자의 재확인 요청을 보고 지급 기록 보완하기";}
                else if(f.received()==f.amount()){code="COMPLETE_SETTLEMENT";label="수령 확인된 금액을 확인하고 정산 완료하기";}
                else{code="RECORD_PAYMENT";label="남은 계약 금액의 지급 기록 남기기";}
            }
            add(h,now,workBlocked,mine,waiting,code,label,side,type,id,api,null);
        }
        if(mine.isEmpty()&&waiting.isEmpty())notices.add("프로젝트 상세에서 현재 상태를 확인해 주세요.");
        return group(h,mine,waiting,notices);
    }
    private void add(DashboardMapper.Head h,LocalDateTime now,String blocked,List<Action> mine,List<Action> waiting,String code,String label,String side,String type,long id,String api,LocalDateTime due){
        boolean own=h.side().equals(side);var a=new Action(code,own?label:side.equals("CLIENT")?"의뢰인 처리 대기 · "+label:"개발자 처리 대기 · "+label,side,type,str(id),api,own&&blocked==null,time(due),due!=null&&!due.isAfter(now),own?blocked:null);(own?mine:waiting).add(a);
    }
    private TaskGroup group(DashboardMapper.Head h, List<Action> mine, List<Action> waiting, List<String> notices) {
        ContractEntry entry = h.phase().equals("NEGOTIATING") && h.contractSourceId() != null
                ? new ContractEntry(h.entryRoute(), str(h.contractSourceId())) : null;
        return new TaskGroup("WORKSPACE", str(h.id()), str(h.id()), h.title(), h.side(), h.phase(),
                List.copyOf(mine), List.copyOf(waiting), List.copyOf(notices), entry);
    }
    private boolean closed(DashboardMapper.Head h){return Set.of("CLOSED_NORMAL","CLOSED_EARLY","NEGOTIATION_CLOSED").contains(h.phase());}
    private static String workspace(long id){return "/api/v1/workspaces/"+id;}
    private static String str(Long id){return id==null?null:id.toString();}
    private static OffsetDateTime time(LocalDateTime t){return t==null?null:t.atOffset(ZoneOffset.UTC);}
    private static void side(String s){if(!Set.of("ALL","CLIENT","DEVELOPER").contains(s))throw invalid();}
    private static void page(int n){if(n<1||n>50)throw invalid();}
    private record Cursor(LocalDateTime created,String kind,long id) {}
    private static String encode(DashboardMapper.Feed f){return Base64.getUrlEncoder().withoutPadding().encodeToString((f.createdAt()+"|"+f.kind()+"|"+f.id()).getBytes(StandardCharsets.UTF_8));}
    private static Cursor decode(String raw){if(raw==null)return null;try{if(raw.length()>200||raw.isBlank())throw new IllegalArgumentException();String[] p=new String(Base64.getUrlDecoder().decode(raw),StandardCharsets.UTF_8).split("\\|",-1);if(p.length!=3||!Set.of("WORKSPACE","INVITATION","SELECTION_OFFER","APPLICATION").contains(p[1]))throw new IllegalArgumentException();var t=LocalDateTime.parse(p[0]);long id=Long.parseLong(p[2]);if(id<1||t.getYear()<1000||t.getYear()>9999)throw new IllegalArgumentException();return new Cursor(t,p[1],id);}catch(RuntimeException ex){throw invalid();}}
    private static ApiException invalid(){return new ApiException(400,"VALIDATION_FAILED","역할·단계·보관 조건과 목록 개수·커서를 확인해 주세요.");}
}
