package com.ssafy.scope.draft;

import com.ssafy.scope.auth.*;
import com.ssafy.scope.common.*;
import java.util.*;
import java.util.function.Function;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.*;
import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.draft.DraftDtos.*;

@Service @Profile("db")
public class DraftService {
    private static final String CONTENT_VERSION="draft-content-v1";
    private final MemberMapper members;
    private final DraftMapper drafts;
    private final IdempotentCommands commands;
    private final JsonMapper json;
    private final DraftHash hashes;
    public DraftService(MemberMapper members,DraftMapper drafts,IdempotentCommands commands,JsonMapper json,DraftHash hashes){
        this.members=members;this.drafts=drafts;this.commands=commands;this.json=json;this.hashes=hashes;
    }
    private Member user(boolean lock,boolean newTrade){
        var actor=SessionActor.current();var m=lock?members.lock(actor.memberId()):members.findPublic(actor.memberId());
        if(m==null||m.authVersion()!=actor.authVersion()||!m.accountType().equals(actor.accountType())||!(m.status().equals("ACTIVE")||m.status().equals("RESTRICTED")))throw ApiException.unauthorized();
        if(!m.accountType().equals("USER"))throw new ApiException(403,"ACTION_NOT_ALLOWED","일반 회원 본인의 의뢰 초안만 관리할 수 있습니다.");
        if(newTrade&&!m.status().equals("ACTIVE"))throw new ApiException(403,"NEW_TRADE_NOT_ALLOWED","거래 제한 중에는 새 의뢰를 만들거나 상담할 수 없습니다.");
        return m;
    }
    @Transactional(readOnly=true)
    public DraftView get(long id){return view(required(id,user(false,false).id(),false));}
    @Transactional(readOnly=true)
    public DraftPage list(boolean includeArchived,Long cursor,int limit){
        var m=user(false,false);if(limit<1||limit>50||(cursor!=null&&cursor<=0))throw invalid("조회 수는 1~50, 커서는 양의 번호로 보내 주세요.");
        var rows=drafts.list(m.id(),includeArchived,cursor,limit+1);boolean more=rows.size()>limit;
        var page=rows.stream().limit(limit).map(r->{var c=content(r);return new DraftSummary(Long.toString(r.id()),r.title(),r.rowVersion(),(int)c.items().stream().filter(i->i.kind()==Kind.FEATURE).count(),(int)c.items().stream().filter(i->i.kind()==Kind.CONDITION).count(),r.archivedAt()!=null,r.archivedAt()==null&&!r.linkedPosting());}).toList();
        return new DraftPage(page,more?page.getLast().draftId():null);
    }
    @Transactional
    public DraftView create(SaveDraft input,String key){
        var m=user(true,true);
        if(input.expectedVersion()!=null&&input.expectedVersion()!=0)throw invalid("새 초안의 expectedVersion은 생략하거나 0으로 보내 주세요.");
        return commands.run(m.id(),"DRAFT_CREATE",key,input,DraftView.class,()->{
            var items=normalize(input.items(),List.of());var content=fields(input,items);
            drafts.insert(m.id(),input.title(),json.writeValueAsString(content));
            return view(required(drafts.lastInsertId(),m.id(),false));
        });
    }
    @Transactional
    public DraftView update(long id,SaveDraft input,String key){
        if(input.expectedVersion()==null)throw invalid("최신 초안의 expectedVersion을 보내 주세요.");
        return change(id,input.expectedVersion(),"DRAFT_SAVE",key,List.of(id,input),row->{
            var old=content(row);
            var next=fields(input,normalize(input.items(),old.items()));
            var c=retainContext(old,next,Boolean.TRUE.equals(input.discardConsultationAnswers()) ? List.of() : old.consultationAnswers());
            persist(row,input.title(),c);return view(required(id,row.ownerId(),false));
        });
    }
    @Transactional
    public DraftView addItem(long id,ItemCommand input,String key){
        return change(id,input.expectedVersion(),"DRAFT_ITEM_ADD",key,List.of(id,input),row->{
            var old=content(row);if(input.item().itemId()!=null)throw invalid("새 항목의 ID는 서버에서 발급합니다.");
            var items=new ArrayList<>(old.items());items.add(normalize(List.of(input.item()),List.of()).getFirst());
            unique(items);persist(row,row.title(),withItems(old,items));return view(required(id,row.ownerId(),false));
        });
    }
    @Transactional
    public DraftView updateItem(long id,String itemId,ItemCommand input,String key){
        return change(id,input.expectedVersion(),"DRAFT_ITEM_EDIT",key,List.of(id,itemId,input),row->{
            var old=content(row);var existing=findItem(old,itemId);var requested=input.item();
            if(requested.itemId()!=null&&!requested.itemId().equals(itemId))throw invalid("경로와 항목 ID가 다릅니다.");
            var bound=new ItemInput(itemId,requested.itemKey(),requested.kind(),requested.audience(),requested.title(),requested.text(),requested.state());
            var updated=normalize(List.of(bound),List.of(existing)).getFirst();
            var items=old.items().stream().map(i->i.itemId().equals(itemId)?updated:i).toList();
            persist(row,row.title(),withItems(old,items));return view(required(id,row.ownerId(),false));
        });
    }
    @Transactional
    public DraftView deleteItem(long id,String itemId,long version,String key){
        return change(id,version,"DRAFT_ITEM_DELETE",key,List.of(id,itemId,version),row->{
            var old=content(row);findItem(old,itemId);
            persist(row,row.title(),withItems(old,old.items().stream().filter(i->!i.itemId().equals(itemId)).toList()));
            return view(required(id,row.ownerId(),false));
        });
    }
    @Transactional
    public Archived archive(long id,long version,String key){
        var m=user(true,false);
        return commands.run(m.id(),"DRAFT_ARCHIVE",key,List.of(id,version),Archived.class,()->{
            var row=required(id,m.id(),true);editable(row);VersionGuard.matches(row.rowVersion(),version);
            if(drafts.archive(id,m.id(),version)!=1)throw stale();drafts.invalidateConsultations(id);return new Archived(Long.toString(id),version+1,true);
        });
    }
    // Later AI result application must call this inside the same transaction as its writes.
    @Transactional(propagation=Propagation.MANDATORY)
    public DraftView lockCurrentForConsultation(long id,long version,String scopeHash){
        var m=user(true,true);var row=required(id,m.id(),true);editable(row);var current=view(row);
        VersionGuard.matches(current.rowVersion(),version);if(!current.scopeHash().equals(scopeHash))throw stale();return current;
    }
    @Transactional(readOnly=true)
    public DraftView consultationBasis(long id,long version){
        var m=user(false,true);var row=required(id,m.id(),false);editable(row);VersionGuard.matches(row.rowVersion(),version);
        if(content(row).brief().isBlank())throw invalid("상담할 의뢰 내용을 먼저 적어 주세요.");return view(row);
    }
    public boolean matchesConsultationBasis(DraftMapper.Row row,long version,String scopeHash){return row!=null&&row.archivedAt()==null&&!row.linkedPosting()&&row.rowVersion()==version&&view(row).scopeHash().equals(scopeHash);}
    @Transactional(propagation=Propagation.MANDATORY)
    public DraftView saveConsultationAnswers(long id,long version,List<ConsultationAnswer> submitted){
        var m=user(true,true);var row=required(id,m.id(),true);editable(row);VersionGuard.matches(row.rowVersion(),version);var old=content(row);
        var answers=new LinkedHashMap<String,ConsultationAnswer>();
        old.consultationAnswers().forEach(a->answers.put(a.questionId(),a));
        submitted.forEach(a->answers.put(a.questionId(),a));
        if(answers.size()>50)throw invalid("저장할 상담 답변은 50개까지입니다.");
        persist(row,row.title(),retainContext(old,old,List.copyOf(answers.values())));
        return view(required(id,m.id(),false));
    }
    public record ProposedItem(String sourceItemId,String itemKey,Kind kind,Audience audience,String title,String text,State state,String aiRunId,List<String> answerRefs) {}
    public record AppliedItem(String sourceItemId,String draftItemId) {}
    public record AppliedDraft(DraftView draft,List<AppliedItem> appliedItems) {}
    @Transactional(propagation=Propagation.MANDATORY)
    public AppliedDraft applyConsultationItems(long id,long version,List<ProposedItem> selected){
        var m=user(true,true);var row=required(id,m.id(),true);editable(row);VersionGuard.matches(row.rowVersion(),version);var old=content(row);var items=new ArrayList<>(old.items());var mapping=new ArrayList<AppliedItem>();
        var receipts=new LinkedHashMap<String,AppliedSource>();
        old.appliedSources().forEach(r -> receipts.put(r.draftItemId(),r));
        for(var suggestion:selected){
            var existing=items.stream().filter(i->i.itemId().equals(suggestion.sourceItemId())).findFirst().orElse(null);
            String key=existing!=null?existing.itemKey():(suggestion.itemKey().matches("[a-z][a-z0-9_-]{0,39}")?suggestion.itemKey():null);
            var input=new ItemInput(existing==null?null:existing.itemId(),key,suggestion.kind(),suggestion.audience(),suggestion.title(),suggestion.text(),suggestion.state());
            var normalized=normalize(List.of(input),existing==null?List.of():List.of(existing)).getFirst();
            if(existing==null)items.add(normalized);else items.set(items.indexOf(existing),normalized);
            receipts.put(normalized.itemId(),new AppliedSource(normalized.itemId(),suggestion.aiRunId(),version+1,suggestion.answerRefs()));
            mapping.add(new AppliedItem(suggestion.sourceItemId(),normalized.itemId()));
        }
        unique(items);persist(row,row.title(),new Content(old.schemaVersion(),old.brief(),items,old.budgetMode(),old.budgetAmountWon(),old.deadlineMode(),old.desiredCompletionDate(),old.consultationAnswers(),List.copyOf(receipts.values())));
        return new AppliedDraft(view(required(id,m.id(),false)),List.copyOf(mapping));
    }
    private DraftView change(long id,long version,String operation,String key,Object input,Function<DraftMapper.Row,DraftView> action){
        var m=user(true,false);
        return commands.run(m.id(),operation,key,input,DraftView.class,()->{
            var row=required(id,m.id(),true);editable(row);VersionGuard.matches(row.rowVersion(),version);return action.apply(row);
        });
    }
    private DraftMapper.Row required(long id,long owner,boolean lock){
        if(id<=0)throw invalid("초안 번호를 확인해 주세요.");var row=lock?drafts.lock(id,owner):drafts.find(id,owner);
        if(row==null)throw ApiException.hidden();return row;
    }
    private void editable(DraftMapper.Row row){if(row.archivedAt()!=null||row.linkedPosting())throw new ApiException(409,"DRAFT_NOT_EDITABLE","보관했거나 공고에 연결한 초안은 수정할 수 없습니다.");}
    private Content content(DraftMapper.Row row){
        // Preserve the earlier empty synthetic skeleton without pretending it contains requirements.
        if(json.readTree(row.contentJson()).isEmpty())return new Content(CONTENT_VERSION,"",List.of(),BudgetMode.NEGOTIABLE,null,DeadlineMode.NEGOTIABLE,null);
        var c=json.readValue(row.contentJson(),Content.class);
        if(!CONTENT_VERSION.equals(c.schemaVersion()))throw new ApiException(409,"DRAFT_CONTENT_UNSUPPORTED","이 초안의 저장 형식을 확인해야 합니다.");
        return c;
    }
    private Content fields(SaveDraft input,List<ItemView> items){
        Long amount=null;
        if(input.budgetMode()==BudgetMode.NEGOTIABLE){if(input.budgetAmountWon()!=null)throw invalid("예산 협의를 선택하면 금액을 비워 주세요.");}
        else{
            if(input.budgetAmountWon()==null)throw invalid("예산 금액을 입력해 주세요.");
            try{amount=input.budgetAmountWon().longValueExact();}catch(ArithmeticException ex){throw invalid("예산은 원 단위 정수로 입력해 주세요.");}
            if(amount<=0||amount>999999999999999L)throw invalid("예산 범위를 확인해 주세요.");
        }
        if((input.deadlineMode()==DeadlineMode.NEGOTIABLE)!=(input.desiredCompletionDate()==null))throw invalid("희망 완료일과 협의 선택을 확인해 주세요.");
        if(input.desiredCompletionDate()!=null&&(input.desiredCompletionDate().getYear()<1000||input.desiredCompletionDate().getYear()>9999))throw invalid("날짜 연도를 확인해 주세요.");
        return new Content(CONTENT_VERSION,input.brief(),List.copyOf(items),input.budgetMode(),amount,input.deadlineMode(),input.desiredCompletionDate());
    }
    private List<ItemView> normalize(List<ItemInput> inputs,List<ItemView> old){
        Map<String,ItemView> byId=new HashMap<>();old.forEach(i->byId.put(i.itemId(),i));
        var result=new ArrayList<ItemView>();
        for(var input:inputs){
            var previous=input.itemId()==null?null:byId.get(input.itemId());
            if(input.itemId()!=null&&previous==null)throw invalid("현재 초안에 없는 항목 ID입니다.");
            String id=previous==null?UUID.randomUUID().toString():previous.itemId();
            String key=previous==null?(input.itemKey()==null?"i_"+UUID.randomUUID().toString().replace("-",""):input.itemKey()):previous.itemKey();
            if(previous!=null&&input.itemKey()!=null&&!input.itemKey().equals(previous.itemKey()))throw invalid("항목 키는 유지하고 내용만 수정해 주세요.");
            if(input.state()==State.KNOWN&&input.text().isBlank())throw invalid("확정한 항목에는 내용을 적어 주세요.");
            result.add(new ItemView(id,key,input.kind(),input.audience(),input.title(),input.text(),input.state()));
        }
        unique(result);return List.copyOf(result);
    }
    private void unique(List<ItemView> items){
        if(items.size()>50)throw invalid("기능·조건은 총 50개까지 저장할 수 있습니다.");
        Set<String> ids=new HashSet<>(),keys=new HashSet<>();
        for(var item:items)if(!ids.add(item.itemId())||!keys.add(item.itemKey()))throw invalid("항목 ID와 키는 중복될 수 없습니다.");
    }
    private ItemView findItem(Content content,String id){return content.items().stream().filter(i->i.itemId().equals(id)).findFirst().orElseThrow(ApiException::hidden);}
    private Content withItems(Content c,List<ItemView> items) {
        unique(items);
        var next=new Content(c.schemaVersion(),c.brief(),List.copyOf(items),c.budgetMode(),c.budgetAmountWon(),c.deadlineMode(),c.desiredCompletionDate());
        return retainContext(c,next,c.consultationAnswers());
    }

    Content retainContext(Content old,Content next,List<ConsultationAnswer> answers) {
        var refs=new HashSet<String>();
        for (var a:answers) refs.add("answer-"+hashes.sha(a.aiRunId()+":"+a.questionId()));
        var unchanged=new HashSet<>(old.items());
        unchanged.retainAll(next.items());
        var kept=new HashSet<String>();
        unchanged.forEach(item->kept.add(item.itemId()));
        var sources=old.appliedSources().stream().filter(s->kept.contains(s.draftItemId()))
                .map(s->new AppliedSource(s.draftItemId(),s.aiRunId(),s.draftVersion(),
                        s.answerRefs().stream().filter(refs::contains).toList())).toList();
        return new Content(next.schemaVersion(),next.brief(),next.items(),next.budgetMode(),next.budgetAmountWon(),
                next.deadlineMode(),next.desiredCompletionDate(),answers,sources);
    }
    private void persist(DraftMapper.Row row,String title,Content c){if(drafts.update(row.id(),row.ownerId(),row.rowVersion(),title,json.writeValueAsString(c))!=1)throw stale();drafts.invalidateConsultations(row.id());}
    private DraftView view(DraftMapper.Row row){var c=content(row);return new DraftView(Long.toString(row.id()),row.title(),c.brief(),c.items(),c.budgetMode(),c.budgetAmountWon(),c.deadlineMode(),c.desiredCompletionDate(),row.rowVersion(),hashes.scope(row.id(),row.rowVersion(),row.title(),c),row.archivedAt()!=null,row.archivedAt()==null&&!row.linkedPosting(),c.consultationAnswers(),c.appliedSources());}
    private ApiException invalid(String message){return new ApiException(400,"VALIDATION_FAILED",message);}
    private ApiException stale(){return new ApiException(409,"STALE_REVISION","초안이 변경되었습니다. 최신 내용을 다시 불러와 주세요.");}
}
