package com.ssafy.scope.draft;

import java.util.*;
import com.ssafy.scope.common.ApiException;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/** Internal adapter only: no HTTP model call, consent assertion, AI-run creation or automatic application. */
@Component @Profile("db")
public class ConsultationInputBuilder {
    public static final String VERSION="java-ai-handoff-v3.0.0";
    public record Context(String draft_id,Long draft_version,String posting_revision_id,String application_revision_id,
        String workspace_id,String agreement_revision_id,String work_request_id,String delivery_id,Long state_epoch,Long evidence_epoch,String scope_hash) {}
    public record Source(String source_id,String kind,String role,long version,String content_hash,String text,
        String document_id,Integer start_offset,Integer end_offset) {}
    public record Item(String item_id,String item_key,String kind,String title,String text,String state,List<String> source_ids) {}
    public record Answer(String question_id,String answer_text) {}
    public record Payload(String brief,List<Item> known_items,List<Answer> answers) {}
    public record Restrictions(boolean read_only,boolean allowlisted_sources_only,boolean external_fetch_allowed) {}
    public record Request(String schema_version,String request_id,String task,Context context,Payload payload,List<Source> sources,Restrictions restrictions) {}
    public record Prepared(Request request,String requestSha256,int utf8Bytes,byte[] requestBody) {
        public Prepared { requestBody=requestBody.clone(); }
        @Override public byte[] requestBody(){return requestBody.clone();}
    }
    private final DraftService drafts;
    private final DraftHash hashes;
    private final JsonMapper json;
    public ConsultationInputBuilder(DraftService drafts,DraftHash hashes,JsonMapper json){this.drafts=drafts;this.hashes=hashes;this.json=json;}
    public Prepared prepare(long draftId,long expectedVersion,String requestId){
        if(requestId==null||!requestId.matches("[A-Za-z0-9._:-]{1,120}"))throw new ApiException(400,"VALIDATION_FAILED","상담 요청 ID를 확인해 주세요.");
        var draft=drafts.consultationBasis(draftId,expectedVersion);var sources=new ArrayList<Source>();var items=new ArrayList<Item>();
        if(!draft.title().isBlank())sources.add(source("draft-"+draft.draftId()+"-title",draft.rowVersion(),draft.title()));
        sources.add(source("draft-"+draft.draftId()+"-brief",draft.rowVersion(),draft.brief()));
        sources.add(source("draft-"+draft.draftId()+"-budget",draft.rowVersion(),draft.budgetMode()==DraftDtos.BudgetMode.NEGOTIABLE?"예산: 협의":"예산: "+draft.budgetAmountWon()+"원"));
        sources.add(source("draft-"+draft.draftId()+"-deadline",draft.rowVersion(),draft.deadlineMode()==DraftDtos.DeadlineMode.NEGOTIABLE?"희망 완료일: 협의":"희망 완료일: "+draft.desiredCompletionDate()));
        for(var item:draft.items()){
            String sid="draft-"+draft.draftId()+"-item-"+item.itemId();
            sources.add(source(sid,draft.rowVersion(),"[사용 대상: "+item.audience().name()+"]\n"+item.title()+"\n"+item.text()));
            items.add(new Item(item.itemId(),item.itemKey(),item.kind().name(),item.title(),item.text(),item.state().name(),List.of(sid)));
        }
        var answers=new ArrayList<Answer>();
        for(var answer:draft.consultationAnswers()){
            answers.add(new Answer(answer.questionId(),answer.answerText()));
            String sid="answer-"+hashes.sha(answer.aiRunId()+":"+answer.questionId());
            sources.add(source(sid,draft.rowVersion(),"[사장님 상담 답변 / 원 상담 "+answer.aiRunId()+" / 질문 "+answer.questionId()+"]\n"+answer.questionText()+"\n답변: "+answer.answerText()));
        }
        var request=new Request(VERSION,requestId,"CONSULT",new Context(draft.draftId(),draft.rowVersion(),null,null,null,null,null,null,null,null,draft.scopeHash()),
            new Payload(draft.brief(),List.copyOf(items),List.copyOf(answers)),List.copyOf(sources),new Restrictions(true,true,false));
        // Shared v3 transport limit. Never truncate a requirement or silently omit a source.
        byte[] bytes=json.writeValueAsBytes(request);int size=bytes.length;
        if(size>256*1024)throw new ApiException(413,"AI_INPUT_TOO_LARGE","상담 입력이 너무 큽니다. 초안 내용을 나눠서 정리해 주세요.");
        return new Prepared(request,hashes.shaBytes(bytes),size,bytes);
    }
    private Source source(String id,long version,String text){
        return new Source(id,"DRAFT","CANDIDATE_UNCONFIRMED",version,hashes.sha(text),text,null,0,text.codePointCount(0,text.length()));
    }
}
