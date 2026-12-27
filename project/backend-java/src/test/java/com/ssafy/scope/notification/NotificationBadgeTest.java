package com.ssafy.scope.notification;

import com.ssafy.scope.auth.SessionActor;
import com.ssafy.scope.notification.persistence.NotificationMapper;
import java.util.List;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class NotificationBadgeTest {
    @AfterEach void clearSession() { SecurityContextHolder.clearContext(); }

    @Test void countUsesSignedInMemberAndIsIndependentOfPageSize() throws Exception {
        var actor = new SessionActor(7L, 1L, "USER");
        SecurityContextHolder.getContext().setAuthentication(
            UsernamePasswordAuthenticationToken.authenticated(actor, null, List.of()));
        var rows = mock(NotificationMapper.class);
        var mvc = MockMvcBuilders.standaloneSetup(new NotificationController(new NotificationService(rows))).build();
        when(rows.unreadCount(7L)).thenReturn(101L, 100L);
        when(rows.lockOwned(7L, List.of(5L))).thenReturn(List.of(5L));

        mvc.perform(get("/api/v1/notifications?countOnly=true&limit=1&member=42"))
            .andExpect(status().isOk()).andExpect(jsonPath("$.data.unreadCount").value(101))
            .andExpect(jsonPath("$.data.items").doesNotExist());
        verify(rows, never()).list(anyLong(), any(), anyInt());
        mvc.perform(post("/api/v1/notifications/5/read")).andExpect(status().isOk())
            .andExpect(jsonPath("$.data.read").value(true))
            .andExpect(jsonPath("$.data.unreadCount").value(100));
        verify(rows).readOwned(7L, List.of(5L));
        mvc.perform(get("/api/v1/notifications?limit=1")).andExpect(status().isOk())
            .andExpect(jsonPath("$.data.items").isArray());
        verify(rows).list(7L, null, 2);
    }
}
