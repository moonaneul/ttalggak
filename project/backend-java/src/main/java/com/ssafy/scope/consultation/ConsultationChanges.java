package com.ssafy.scope.consultation;

import com.ssafy.scope.common.*;
import com.ssafy.scope.draft.*;
import java.util.*;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.consultation.ConsultationDtos.*;

@Service @Profile("db")
public class ConsultationChanges {
    private final ConsultationTransactions consultations;
    private final DraftService drafts;
    private final ConsultationMapper runs;
    private final IdempotentCommands commands;
    private final JsonMapper json;
    public ConsultationChanges(ConsultationTransactions consultations,DraftService drafts,ConsultationMapper runs,IdempotentCommands commands,JsonMapper json){this.consultations=consultations;this.drafts=drafts;this.runs=runs;this.commands=commands;this.json=json;}

    @Transactional public DraftDtos.DraftView answer(long draftId,Answers input,String key){
        var actor=consultations.actor();
        return commands.run(actor.id(),"CONSULT_ANSWER",key,List.of(draftId,input),DraftDtos.DraftView.class,()->{
            long runId=runId(input.aiRunId());var result=consultations.requireForDraft(runId,draftId,input.expectedDraftVersion());
            var questions=new HashMap<String,String>();result.path("questions").forEach(q->questions.put(q.path("question_id").asText(),q.path("question").asText()));
            var seen=new HashSet<String>();var answers=new ArrayList<DraftDtos.ConsultationAnswer>();
            for(var answer:input.answers()){
                if(!seen.add(answer.questionId())||!questions.containsKey(answer.questionId()))throw invalid("현재 상담에 나온 서로 다른 질문을 선택해 주세요.");
                answers.add(new DraftDtos.ConsultationAnswer(input.aiRunId(),answer.questionId(),questions.get(answer.questionId()),answer.answerText()));
            }
            var updated=drafts.saveConsultationAnswers(draftId,input.expectedDraftVersion(),answers);
            runs.turn(draftId,runId,actor.id(),"OWNER_ANSWER",json.writeValueAsString(Map.of("previousDraftVersion",input.expectedDraftVersion(),"answers",answers)),updated.rowVersion());
            return updated;
        });
    }
    @Transactional public DraftService.AppliedDraft apply(long draftId,Apply input,String key){
        var actor=consultations.actor();
        return commands.run(actor.id(),"CONSULT_APPLY",key,List.of(draftId,input),DraftService.AppliedDraft.class,()->{
            long runId=runId(input.aiRunId());var result=consultations.requireForDraft(runId,draftId,input.expectedDraftVersion());
            var available=new HashMap<String,tools.jackson.databind.JsonNode>();result.path("suggested_items").forEach(i->available.put(i.path("item_id").asText(),i));
            var selected=new ArrayList<DraftService.ProposedItem>();var seen=new HashSet<String>();
            for(var choice:input.selectedItems()){
                var item=available.get(choice.itemId());
                if(!seen.add(choice.itemId())||item==null)throw invalid("현재 상담에서 제안한 서로 다른 항목을 선택해 주세요.");
                selected.add(new DraftService.ProposedItem(choice.itemId(),item.path("item_key").asText(),DraftDtos.Kind.valueOf(item.path("kind").asText()),choice.audience(),item.path("title").asText(),item.path("text").asText(),DraftDtos.State.valueOf(item.path("state").asText())));
            }
            var applied=drafts.applyConsultationItems(draftId,input.expectedDraftVersion(),selected);
            runs.turn(draftId,runId,actor.id(),"OWNER_APPLY",json.writeValueAsString(Map.of("previousDraftVersion",input.expectedDraftVersion(),"selectedItems",input.selectedItems(),"appliedItems",applied.appliedItems())),applied.draft().rowVersion());
            return applied;
        });
    }
    private long runId(String value){try{long id=Long.parseLong(value);if(id>0)return id;}catch(NumberFormatException ignored){}throw invalid("상담 번호를 확인해 주세요.");}
    private ApiException invalid(String message){return new ApiException(400,"VALIDATION_FAILED",message);}
}
