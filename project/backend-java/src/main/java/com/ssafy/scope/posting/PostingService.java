package com.ssafy.scope.posting;
import com.ssafy.scope.auth.*;
import com.ssafy.scope.common.*;
import com.ssafy.scope.draft.*;
import java.time.*;
import java.util.*;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.posting.PostingDtos.*;
@Service @Profile("db")
public class PostingService {
    public static final List<String> MATCHING_ROUTES=List.of("DIRECT_APPLICATION","AI_RECOMMENDATION_INVITE","DIRECT_INVITE");
    private final MemberMapper members;private final DraftMapper draftRows;private final DraftService drafts;private final PostingMapper postings;private final IdempotentCommands commands;private final DraftHash hashes;private final JsonMapper json;
    public PostingService(MemberMapper members,DraftMapper draftRows,DraftService drafts,PostingMapper postings,IdempotentCommands commands,DraftHash hashes,JsonMapper json){this.members=members;this.draftRows=draftRows;this.drafts=drafts;this.postings=postings;this.commands=commands;this.hashes=hashes;this.json=json;}
    private Member actor(boolean write){var s=SessionActor.current();var m=write?members.lock(s.memberId()):members.findPublic(s.memberId());if(m==null||m.authVersion()!=s.authVersion()||!m.accountType().equals(s.accountType())||!Set.of("ACTIVE","RESTRICTED").contains(m.status()))throw ApiException.unauthorized();if(!m.accountType().equals("USER"))throw new ApiException(403,"ACTION_NOT_ALLOWED","일반 회원 본인의 공고만 관리할 수 있습니다.");if(write&&!m.status().equals("ACTIVE"))throw new ApiException(403,"NEW_TRADE_NOT_ALLOWED","현재 계정은 새 공고를 게시할 수 없습니다.");return m;}
    @Transactional public Detail publish(Publish input,String key){
        var owner=actor(true);return commands.run(owner.id(),"POSTING_PUBLISH",key,input,Detail.class,()->{
            long draftId=id(input.draftId());var row=draftRows.lock(draftId,owner.id());if(row==null)throw ApiException.hidden();
            var d=drafts.lockCurrentForConsultation(draftId,input.expectedDraftVersion(),drafts.get(draftId).scopeHash());
            if(d.title().isBlank()||d.brief().isBlank()||d.items().stream().noneMatch(i->i.kind()==DraftDtos.Kind.FEATURE&&i.state()!=DraftDtos.State.EXCLUDED))throw invalid("공고 제목·설명과 모집할 기능을 하나 이상 작성해 주세요.");
            var deadline=input.recruitDeadline().toInstant();if(!deadline.isAfter(Instant.now())||LocalDateTime.ofInstant(deadline,ZoneOffset.UTC).getYear()<1000||LocalDateTime.ofInstant(deadline,ZoneOffset.UTC).getYear()>9999)throw invalid("모집 마감은 현재보다 이후의 날짜·시간으로 입력해 주세요.");
            var snapshot=new Snapshot("posting-public-v1",d.rowVersion(),d.scopeHash(),d.title(),d.brief(),d.items(),d.budgetMode(),d.budgetAmountWon(),d.deadlineMode(),d.desiredCompletionDate());
            postings.insertPosting(owner.id(),draftId,LocalDateTime.ofInstant(deadline,ZoneOffset.UTC));long posting=postings.lastId();
            postings.insertRevision(posting,d.title(),d.budgetMode()==DraftDtos.BudgetMode.AMOUNT?"FIXED":"NEGOTIABLE",d.budgetAmountWon(),json.writeValueAsString(snapshot),hashes.canonical(snapshot),d.deadlineMode().name(),d.desiredCompletionDate());long revision=postings.lastId();
            for(var item:d.items())postings.insertItem(posting,revision,item.itemKey(),item.kind().name(),item.audience().name(),item.title(),item.text(),item.state()==DraftDtos.State.UNDECIDED?"UNDECIDED":"KNOWN",switch(item.state()){case KNOWN->"INCLUDED";case UNDECIDED->"DEFERRED";case EXCLUDED->"EXCLUDED";});
            if(postings.open(posting,revision)!=1)throw new IllegalStateException("Posting open failed");draftRows.invalidateConsultations(draftId);
            return detail(postings.owned(posting,owner.id()));
        });
    }
    @Transactional(readOnly=true)
    public Detail publicView(long id) { return detail(publicRow(id),true); }

    // Applications and AI must use the validated immutable snapshot.
    @Transactional(readOnly=true)
    public Detail get(long id) { return detail(publicRow(id)); }

    private PostingMapper.Row publicRow(long id) {
        var row=postings.publicDetail(id);
        if(row==null) throw ApiException.hidden();
        return row;
    }
    @Transactional(readOnly=true)
    public Page search(String q,String cursor,int limit,String status,String sort) {
        if(!Set.of("OPEN","ENDED").contains(status))throw invalid("모집 중 또는 모집 마감을 선택해 주세요.");
        if(!Set.of("LATEST","DEADLINE").contains(sort))throw invalid("정렬 기준을 확인해 주세요.");
        if(q!=null&&q.codePointCount(0,q.length())>100)throw invalid("검색어는100자 이내로 입력해 주세요.");
        var position=searchCursor(cursor,sort);
        page(position.id(),limit);
        String term=q==null||q.isBlank()?null:"%"+q.strip().replace("!","!!").replace("%","!%").replace("_","!_")+"%";
        return page(postings.search(term,position.id(),limit+1,status,sort,position.deadline()),limit,sort);
    }
    private record SearchCursor(Long id,LocalDateTime deadline) {}
    private SearchCursor searchCursor(String cursor,String sort) {
        if(cursor==null)return new SearchCursor(null,null);
        try {
            if("LATEST".equals(sort))return new SearchCursor(Long.parseLong(cursor),null);
            var parts=cursor.split("\\|",-1);
            if(parts.length!=2)throw invalid("마감순 조회 커서를 확인해 주세요.");
            var deadline=LocalDateTime.parse(parts[0]);
            if(deadline.getYear()<1000||deadline.getYear()>9999)throw invalid("마감순 조회 커서를 확인해 주세요.");
            return new SearchCursor(Long.parseLong(parts[1]),deadline);
        } catch(NumberFormatException|DateTimeException e) {
            throw invalid("조회 커서를 확인해 주세요.");
        }
    }
    @Transactional(readOnly=true) public Page mine(Long cursor,int limit){page(cursor,limit);return page(postings.mine(actor(false).id(),cursor,limit+1),limit,"LATEST");}
    private Page page(List<PostingMapper.Row> rows,int limit,String sort) {
        var list=rows.stream().limit(limit).map(r->new Summary(Long.toString(r.id()),Long.toString(r.revisionId()),r.title(),r.effectiveStatus(),r.budgetType().equals("NEGOTIABLE")?DraftDtos.BudgetMode.NEGOTIABLE:DraftDtos.BudgetMode.AMOUNT,r.budgetMin(),DraftDtos.DeadlineMode.valueOf(r.deadlineMode()),r.desiredCompletionDate(),r.recruitDeadline().atOffset(ZoneOffset.UTC))).toList();
        String next=null;
        if(rows.size()>limit) {
            var last=rows.get(limit-1);
            next="DEADLINE".equals(sort)?last.recruitDeadline()+"|"+last.id():Long.toString(last.id());
        }
        return new Page(list,next);
    }
    private void page(Long cursor,int limit){if(limit<1||limit>50||(cursor!=null&&cursor<=0))throw invalid("조회 수는1~50, 커서는 양수로 입력해 주세요.");}
    public Detail decodeSnapshot(PostingMapper.Row r){return detail(r);}
    private Detail detail(PostingMapper.Row r){return detail(r,false);}
    private Detail detail(PostingMapper.Row r,boolean allowLegacyView){
        Snapshot snapshot;
        try {
            var tree=json.readTree(r.publicScopeJson());
            if (tree==null || !tree.isObject()) throw unsupported();
            if (tree.isEmpty() && allowLegacyView) return legacyView(r);
            if (!"posting-public-v1".equals(tree.path("schemaVersion").asText())) throw unsupported();
            snapshot=json.treeToValue(tree,Snapshot.class);
        } catch (JacksonException ex) {
            throw unsupported();
        }
        if(snapshot.items()==null || !hashes.canonical(snapshot).equals(r.snapshotHash()))throw unsupported();
        var rows=postings.items(r.revisionId());if(rows.size()!=snapshot.items().size())throw unsupported();var items=new ArrayList<Item>();
        for(int n=0;n<rows.size();n++){var stored=rows.get(n);var original=snapshot.items().get(n);var state=stored.scopeState().equals("EXCLUDED")?DraftDtos.State.EXCLUDED:stored.knowledgeState().equals("UNDECIDED")?DraftDtos.State.UNDECIDED:DraftDtos.State.KNOWN;
            if(!stored.itemKey().equals(original.itemKey())||!stored.itemType().equals(original.kind().name())||!stored.audience().equals(original.audience().name())||!stored.title().equals(original.title())||!stored.requirementText().equals(original.text())||state!=original.state())throw unsupported();
            items.add(new Item(Long.toString(stored.id()),stored.itemKey(),original.kind(),original.audience(),original.title(),original.text(),state));
        }
        return new Detail(Long.toString(r.id()),Long.toString(r.revisionId()),r.revisionNo(),r.rowVersion(),r.effectiveStatus(),r.nickname(),snapshot.title(),snapshot.brief(),r.serviceType(),r.developmentType(),List.copyOf(items),snapshot.budgetMode(),snapshot.budgetAmountWon(),snapshot.deadlineMode(),snapshot.desiredCompletionDate(),r.recruitDeadline().atOffset(ZoneOffset.UTC),r.snapshotHash(),MATCHING_ROUTES);
    }
    // Early revisions have exactly {}. Never reconstruct missing content from the private draft.
    private Detail legacyView(PostingMapper.Row row) {
        var mode=switch(row.budgetType()) {
            case "FIXED" -> DraftDtos.BudgetMode.AMOUNT;
            case "NEGOTIABLE" -> DraftDtos.BudgetMode.NEGOTIABLE;
            default -> throw unsupported();
        };
        var items=new ArrayList<Item>();
        for(var item:postings.items(row.revisionId())) {
            if("EXCLUDED".equals(item.scopeState())) continue;
            var state="DEFERRED".equals(item.scopeState()) || "UNDECIDED".equals(item.knowledgeState())
                ? DraftDtos.State.UNDECIDED : DraftDtos.State.KNOWN;
            items.add(new Item(Long.toString(item.id()),item.itemKey(),DraftDtos.Kind.valueOf(item.itemType()),
                DraftDtos.Audience.valueOf(item.audience()),item.title(),item.requirementText(),state));
        }
        return new Detail(Long.toString(row.id()),Long.toString(row.revisionId()),row.revisionNo(),row.rowVersion(),
            row.effectiveStatus(),row.nickname(),row.title(),"이전 형식의 공고로 공개된 항목과 모집 조건만 확인할 수 있습니다.",
            row.serviceType(),row.developmentType(),List.copyOf(items),mode,row.budgetMin(),
            DraftDtos.DeadlineMode.valueOf(row.deadlineMode()),row.desiredCompletionDate(),
            row.recruitDeadline().atOffset(ZoneOffset.UTC),row.snapshotHash(),List.of());
    }

    private ApiException unsupported() {
        return new ApiException(409,"POSTING_CONTENT_UNSUPPORTED","공고의 공개 내용을 확인할 수 없어 요청을 진행할 수 없습니다.");
    }

    private long id(String value){try{long id=Long.parseLong(value);if(id>0)return id;}catch(NumberFormatException ignored){}throw invalid("초안 번호를 확인해 주세요.");}
    private ApiException invalid(String message){return new ApiException(400,"VALIDATION_FAILED",message);}
}
