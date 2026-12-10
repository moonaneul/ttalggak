package com.ssafy.scope.posting;
import java.util.*;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.draft.*;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
@Component @Profile("db")
public class PostingAiScopeBuilder {
    public record Scope(String revision_id,String snapshot_hash,List<ConsultationInputBuilder.Item> items) {}
    public record Basis(ConsultationInputBuilder.Context context,Scope posting,List<ConsultationInputBuilder.Source> sources) {}
    private final PostingService postings;private final DraftHash hashes;
    public PostingAiScopeBuilder(PostingService postings,DraftHash hashes){this.postings=postings;this.hashes=hashes;}
    @Transactional(readOnly=true) public Basis prepare(long postingId){
        var p=postings.get(postingId);if(!p.status().equals("OPEN"))throw new ApiException(409,"POSTING_NOT_OPEN","현재 모집 중인 공고가 아닙니다.");
        return basis(p);
    }
    @Transactional(readOnly=true) public Basis forSubmittedApplication(long postingId){return basis(postings.get(postingId));}
    private Basis basis(PostingDtos.Detail p){
        var sources=new ArrayList<ConsultationInputBuilder.Source>();var items=new ArrayList<ConsultationInputBuilder.Item>();
        sources.add(source("posting-"+p.postingRevisionId()+"-title",p.revisionNo(),p.title()));sources.add(source("posting-"+p.postingRevisionId()+"-brief",p.revisionNo(),p.brief()));
        sources.add(source("posting-"+p.postingRevisionId()+"-budget",p.revisionNo(),p.budgetMode()==DraftDtos.BudgetMode.NEGOTIABLE?"예산: 협의":"예산: "+p.budgetAmountWon()+"원"));
        sources.add(source("posting-"+p.postingRevisionId()+"-deadline",p.revisionNo(),p.deadlineMode()==DraftDtos.DeadlineMode.NEGOTIABLE?"희망 완료일: 협의":"희망 완료일: "+p.desiredCompletionDate()));
        for(var item:p.items()){String sid="posting-"+p.postingRevisionId()+"-item-"+item.itemId();sources.add(source(sid,p.revisionNo(),"[사용 대상: "+item.audience()+"]\n"+item.title()+"\n"+item.text()));items.add(new ConsultationInputBuilder.Item(item.itemId(),item.itemKey(),item.kind().name(),item.title(),item.text(),item.state().name(),List.of(sid)));}
        return new Basis(new ConsultationInputBuilder.Context(null,null,p.postingRevisionId(),null,null,null,null,null,null,null,p.snapshotHash()),new Scope(p.postingRevisionId(),p.snapshotHash(),List.copyOf(items)),List.copyOf(sources));
    }
    private ConsultationInputBuilder.Source source(String id,long version,String text){return new ConsultationInputBuilder.Source(id,"POSTING","CANDIDATE_UNCONFIRMED",version,hashes.sha(text),text,null,0,text.codePointCount(0,text.length()));}
}
