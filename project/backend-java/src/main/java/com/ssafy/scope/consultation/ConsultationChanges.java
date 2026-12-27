package com.ssafy.scope.consultation;

import com.ssafy.scope.common.*;
import com.ssafy.scope.draft.*;
import java.util.*;
import java.util.regex.Pattern;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.consultation.ConsultationDtos.*;

@Service @Profile("db")
public class ConsultationChanges {
    // Historic, schema-valid runs may have copied an answer into a card verbatim.
    // Check only selected cards so their valid siblings and manual drafts stay usable.
    private static final Pattern REPLY = Pattern.compile(
        "(?:네+|예+|응|넵|아니요|아니오|아뇨|그래요|맞아요|맞습니다|좋아요|그렇습니다)"
        + "|(?:네+|예+|응|넵)?(?:그(?:랬|렇게(?:했|됐|되었))으면좋겠(?:어요|습니다)|그렇게되면좋겠어요|그렇게해주세요)");
    private static final Pattern QUOTE_QUERY = Pattern.compile(
        "^(?:비용|견적|가격|개발비|예산)?[이가은는]?얼마(?:나|정도)?(?:들|드|나오|일|인|예|죠|할|되|쯤|$)");
    private static final Pattern PERIOD_REPLY = Pattern.compile(
        "(?:최대|약|대략)?(?:[0-9]+|한|두|세|네|일|이|삼|사)(?:개월|달|주일|주|일)(?:이?내|안|정도)?(?:에|로)?"
        + "(?:되었으면좋겠어요|됐으면좋겠어요|이면좋겠어요|해주세요|요)?|다음달까지|일정협의가능");
    private static final Pattern INTERNAL_REFERENCE = Pattern.compile(
        "\\b(?:[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}|[a-f0-9]{64}|draft-[0-9]+-(?:title|brief|deadline|budget|item)"
        + "|q-(?:budget|delivery_date|scope_[a-f0-9]+|primary_action)|FEATURE|CONDITION|UNDECIDED|KNOWN|EXCLUDED)\\b",
        Pattern.CASE_INSENSITIVE);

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
                String title=item.path("title").asText(), text=item.path("text").asText();
                if (item.path("source_ids").isEmpty() || INTERNAL_REFERENCE.matcher(title).find() || INTERNAL_REFERENCE.matcher(text).find()) {
                    throw invalid("제안의 근거와 내용을 확인할 수 없습니다. 다시 상담하거나 초안에 직접 적어 주세요.");
                }
                boolean likeButton = title.strip().equals("좋아요") && !text.isBlank();
                if (bareReply(text) || (!likeButton && bareReply(title))) {
                    throw invalid("답변만 기록된 항목은 반영할 수 없습니다. 다시 상담하거나 초안에 직접 적어 주세요.");
                }
                selected.add(new DraftService.ProposedItem(choice.itemId(),item.path("item_key").asText(),
                    DraftDtos.Kind.valueOf(item.path("kind").asText()),choice.audience(),title,text,
                    DraftDtos.State.valueOf(item.path("state").asText()),input.aiRunId(),
                    item.path("source_ids").valueStream().map(s->s.asText())
                        .filter(s->s.startsWith("answer-")).toList()));
            }
            var applied=drafts.applyConsultationItems(draftId,input.expectedDraftVersion(),selected);
            runs.turn(draftId,runId,actor.id(),"OWNER_APPLY",json.writeValueAsString(Map.of("previousDraftVersion",input.expectedDraftVersion(),"selectedItems",input.selectedItems(),"appliedItems",applied.appliedItems())),applied.draft().rowVersion());
            return applied;
        });
    }
    private static boolean bareReply(String value) {
        String compact = value.replaceAll("[\\s\\p{Z},.!?~。！？]+", "");
        return REPLY.matcher(compact).matches() || QUOTE_QUERY.matcher(compact).find()
            || PERIOD_REPLY.matcher(compact).matches();
    }
    private long runId(String value){try{long id=Long.parseLong(value);if(id>0)return id;}catch(NumberFormatException ignored){}throw invalid("상담 번호를 확인해 주세요.");}
    private ApiException invalid(String message){return new ApiException(400,"VALIDATION_FAILED",message);}
}
