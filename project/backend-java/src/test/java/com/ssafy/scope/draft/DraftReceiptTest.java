package com.ssafy.scope.draft;

import java.util.List;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;
import static com.ssafy.scope.draft.DraftDtos.*;
import static org.junit.jupiter.api.Assertions.*;

class DraftReceiptTest {
    private final JsonMapper json=JsonMapper.builder().build();
    private final DraftHash hashes=new DraftHash(json);
    private final DraftService service=new DraftService(null,null,null,json,hashes);
    private final ItemView one=new ItemView("x","one",Kind.FEATURE,Audience.OWNER,"조회","관리자만",State.KNOWN);
    private final ItemView two=new ItemView("y","two",Kind.FEATURE,Audience.COMMON,"예약","주말",State.KNOWN);
    private final List<ConsultationAnswer> answers=List.of(new ConsultationAnswer("2","q","시간","주말"));
    private final AppliedSource source=new AppliedSource("y","5",6,List.of("answer-"+hashes.sha("2:q")));
    private final Content old=new Content("draft-content-v1","내용",List.of(one,two),BudgetMode.NEGOTIABLE,null,
            DeadlineMode.NEGOTIABLE,null,answers,List.of(source));

    @Test void receiptSurvivesReorderingAndReloadButNotChangingTheItem() {
        var next=new Content(old.schemaVersion(),"수정",List.of(two,one),old.budgetMode(),null,old.deadlineMode(),null);
        var kept=service.retainContext(old,next,answers);
        assertEquals(List.of(source),json.readValue(json.writeValueAsString(kept),Content.class).appliedSources());
        assertEquals(answers,kept.consultationAnswers());
        var changed=new ItemView("y","two",Kind.FEATURE,Audience.OWNER,"예약","평일",State.KNOWN);
        var updated=new Content(old.schemaVersion(),"수정",List.of(changed),old.budgetMode(),null,old.deadlineMode(),null);
        assertTrue(service.retainContext(old,updated,answers).appliedSources().isEmpty());
        var cleared=service.retainContext(old,next,List.of());
        assertTrue(cleared.appliedSources().getFirst().answerRefs().isEmpty());
        assertTrue(cleared.consultationAnswers().isEmpty());
    }

    @Test void provenanceDoesNotChangeScopeOrRequireBackfill() {
        var legacy=json.convertValue(old,tools.jackson.databind.node.ObjectNode.class);
        legacy.remove("appliedSources");
        var before=json.treeToValue(legacy,Content.class);
        assertTrue(before.appliedSources().isEmpty());
        assertEquals(hashes.scope(1,6,"의뢰",before),hashes.scope(1,6,"의뢰",old));
    }
}
