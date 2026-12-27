package com.ssafy.scope.agreement;

import com.ssafy.scope.auth.Member;
import com.ssafy.scope.auth.SessionActor;
import com.ssafy.scope.common.ApiException;
import com.ssafy.scope.common.IdempotentCommands;
import com.ssafy.scope.common.IdempotencyMapper;
import com.ssafy.scope.matching.MatchingAccess;
import com.ssafy.scope.profile.ProfileDtos.ProfileView;
import com.ssafy.scope.profile.ProfileService;
import java.util.List;
import java.util.Map;
import org.apache.ibatis.session.Configuration;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import tools.jackson.databind.json.JsonMapper;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class ProfileFeedbackServiceTest {
    private final ProfileService profiles = mock(ProfileService.class);
    private final FeedbackMapper rows = mock(FeedbackMapper.class);
    private final MatchingAccess access = mock(MatchingAccess.class);
    private final IdempotencyMapper keys = mock(IdempotencyMapper.class);
    private final JsonMapper json = JsonMapper.builder().build();
    private final ProfileFeedbackService service = new ProfileFeedbackService(profiles, rows, access,
            new IdempotentCommands(keys, json), json, null);

    private void login(long id) {
        var actor = new SessionActor(id, 1, "USER");
        SecurityContextHolder.getContext().setAuthentication(
                UsernamePasswordAuthenticationToken.authenticated(actor, null, List.of()));
        when(access.actor(false)).thenReturn(new Member(id, "u", "user", null, "USER", "ACTIVE", 1));
        when(profiles.publicView(2)).thenReturn(new ProfileView("2", "1", "dev", "", "", List.of(),
                true, true, true, 1, List.of()));
        when(rows.installed()).thenReturn(true);
        when(rows.supportsRating()).thenReturn(true);
    }

    @AfterEach void cleanup() { SecurityContextHolder.clearContext(); }

    @Test void hidingRequiresRecipientAndAnExistingFeedbackRow() {
        login(3);
        var hide = new ProfileFeedbackService.Visibility(true);
        assertEquals(404, assertThrows(ApiException.class, () -> service.visibility(2, 7, hide, "a")).status);
        verify(rows, never()).visibility(anyLong(), anyLong(), anyBoolean());
        login(2);
        assertEquals(404, assertThrows(ApiException.class, () -> service.visibility(2, 8, hide, "b")).status);
        when(keys.complete(eq(2L), eq("FEEDBACK_VISIBILITY"), anyString(), anyString())).thenReturn(1);
        when(rows.visibility(2, 7, true)).thenReturn(1);
        assertTrue(service.visibility(2, 7, hide, "c"));
    }

    @Test void hiddenTextIsOwnerOnlyAndAverageRemainsVisible() {
        login(2);
        when(rows.visible(2, null, 11, true)).thenReturn(List.of(new FeedbackMapper.Published(7, "body", "[]", 4, true)));
        when(rows.summary(2)).thenReturn(new FeedbackMapper.Summary(4.0, 1));
        var own = service.page(2, null, 10);
        assertTrue(own.canHide());
        assertTrue(own.items().getFirst().hidden());
        login(3);
        var other = service.page(2, null, 10);
        assertFalse(other.canHide());
        assertTrue(other.items().isEmpty());
        assertEquals(4.0, other.averageRating());
        assertEquals(1, other.ratingCount());
        verify(rows).visible(2, null, 11, false);
    }

    @Test void demoScoresNeverChangeRealFeedbackOrRating() {
        login(3);
        when(rows.summary(2)).thenReturn(new FeedbackMapper.Summary(5.0, 1));
        assertTrue(service.page(2, null, 10).demoReviews().isEmpty());
        when(rows.demoFeedbackInstalled()).thenReturn(true);
        when(rows.demoFeedback(2)).thenReturn(List.of(new FeedbackMapper.Sample(3, "sample")));
        var page = service.page(2, null, 10);
        assertEquals(5.0, page.averageRating());
        assertEquals(1, page.ratingCount());
        assertTrue(page.items().isEmpty());
        assertEquals(3, page.demoReviews().getFirst().rating());
    }

    @Test void legacyAndUpgradedStatementsUseOnlyAvailableColumns() {
        Configuration config = new Configuration();
        config.addMapper(FeedbackMapper.class);
        String prefix = FeedbackMapper.class.getName() + ".";
        var insert = config.getMappedStatement(prefix + "submit");
        var report = config.getMappedStatement(prefix + "reportPublished");
        assertFalse(insert.getBoundSql(Map.of()).getSql().contains("rating"));
        assertTrue(insert.getBoundSql(Map.of("rating", 4)).getSql().contains("rating"));
        assertFalse(report.getBoundSql(Map.of("supportsRating", false)).getSql().contains("profile_hidden"));
        assertTrue(report.getBoundSql(Map.of("supportsRating", true)).getSql().contains("profile_hidden"));
    }
}
