package com.ssafy.scope.agreement;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

class InvitationScopeTest {
    @Test void existingAndNewInvitationsExposeOnlySharedFields() {
        var json = JsonMapper.builder().build();
        var draft = json.readTree("""
           {"title":"의뢰","items":[],"consultationAnswers":["private"],"appliedSources":[{}],"other":"private"}
           """);
        var shared = DirectInvitationService.sharedDraft(draft,json);
        assertEquals(json.readTree("{\"title\":\"의뢰\",\"items\":[]}"), shared);
        assertTrue(draft.has("consultationAnswers"));
    }
}
