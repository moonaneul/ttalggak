package com.ssafy.scope.review;
import java.util.*;
import com.ssafy.scope.draft.*;import com.ssafy.scope.posting.*;import com.ssafy.scope.common.ApiException;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;
@Component @Profile("db")
public class ComparisonInputBuilder {
    public record Answer(String item_id,String state,String text) {}
    public record Payload(PostingAiScopeBuilder.Scope posting,String application_revision_id,List<Answer> answers) {}
    public record Request(String schema_version,String request_id,String task,ConsultationInputBuilder.Context context,Payload payload,List<ConsultationInputBuilder.Source> sources,ConsultationInputBuilder.Restrictions restrictions) {}
    public record Prepared(Request request,byte[] bytes,String hash,String basisHash) {}
    private final PostingAiScopeBuilder postings;private final ReviewMapper rows;private final DraftHash hashes;private final JsonMapper json;
    public ComparisonInputBuilder(PostingAiScopeBuilder postings,ReviewMapper rows,DraftHash hashes,JsonMapper json){this.postings=postings;this.rows=rows;this.hashes=hashes;this.json=json;}
    public Prepared prepare(ReviewAccess.Basis b,String requestId){
        var posting=postings.forSubmittedApplication(b.posting().id());var app=b.application();var sources=new ArrayList<>(posting.sources());var answers=new ArrayList<Answer>();
        for(var a:app.answers()){answers.add(new Answer(a.itemId(),a.state().name(),a.text()));sources.add(source("application-"+app.applicationRevisionId()+"-item-"+a.itemId(),b.head().rowVersion(),a.text()==null?"[미답변: "+a.state().name()+"]":"[지원서 답변: "+a.state().name()+"]\n"+a.text(),"CANDIDATE_UNCONFIRMED"));}
        sources.add(source("application-"+app.applicationRevisionId()+"-plan",b.head().rowVersion(),app.workPlan(),"CANDIDATE_UNCONFIRMED"));
        sources.add(source("application-"+app.applicationRevisionId()+"-costs",b.head().rowVersion(),app.additionalCosts(),"CANDIDATE_UNCONFIRMED"));
        var terms=new LinkedHashMap<String,Object>();terms.put("quote_amount_won",app.quoteAmountWon());terms.put("duration_days",app.durationDays());terms.put("available_start_date",app.availableStartDate());sources.add(source("application-"+app.applicationRevisionId()+"-terms",b.head().rowVersion(),json.writeValueAsString(terms),"CANDIDATE_UNCONFIRMED"));
        // Human clarification proposals supplement the original submission; they never overwrite payload.answers.
        for(var reply:rows.currentReplies(b.head().id(),b.head().revisionId(),b.posting().revisionId())){
            var thread=rows.thread(reply.threadId());String prefix="clarification-"+reply.threadId()+"-reply-"+reply.id();
            sources.add(source(prefix+"-question",reply.replyNo(),thread.questionText(),"ADVISORY_ONLY"));sources.add(source(prefix+"-answer",reply.replyNo(),reply.answerText(),"ADVISORY_ONLY"));sources.add(source(prefix+"-term",reply.replyNo(),reply.proposedTerm(),"ADVISORY_ONLY"));sources.add(source(prefix+"-meta",reply.replyNo(),json.writeValueAsString(Map.of("state","UNCONFIRMED_PROPOSAL","additional_amount_won",reply.additionalAmount(),"additional_days",reply.additionalDays(),"posting_item_id",Long.toString(thread.postingItemId()))),"ADVISORY_ONLY"));
        }
        String basisHash=hashes.canonical(Map.of("postingHash",posting.posting().snapshot_hash(),"applicationHash",app.snapshotHash(),"applicationVersion",b.head().rowVersion(),"sources",sources.stream().map(s->Map.of("id",s.source_id(),"hash",s.content_hash(),"role",s.role())).toList()));
        var request=new Request(ConsultationInputBuilder.VERSION,requestId,"COMPARE",new ConsultationInputBuilder.Context(null,null,app.postingRevisionId(),app.applicationRevisionId(),null,null,null,null,null,null,basisHash),new Payload(posting.posting(),app.applicationRevisionId(),List.copyOf(answers)),List.copyOf(sources),new ConsultationInputBuilder.Restrictions(true,true,false));
        byte[] bytes=json.writeValueAsBytes(request);if(sources.size()>100||bytes.length>262144)throw new ApiException(413,"AI_INPUT_TOO_LARGE","지원서·협의 내용이 일괄 분석 한도를 넘었습니다. 분석할 범위를 정리해 주세요.");return new Prepared(request,bytes,hashes.shaBytes(bytes),basisHash);
    }
    private ConsultationInputBuilder.Source source(String id,long version,String text,String role){if(text.codePointCount(0,text.length())>4000)throw new ApiException(413,"AI_INPUT_TOO_LARGE","분석 근거의 길이를 확인해 주세요.");return new ConsultationInputBuilder.Source(id,"APPLICATION",role,version,hashes.sha(text),text,null,0,text.codePointCount(0,text.length()));}
}
