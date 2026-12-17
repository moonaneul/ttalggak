package com.ssafy.scope.matching;

import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.List;
import java.util.function.Supplier;

import com.ssafy.scope.auth.Member;
import com.ssafy.scope.common.ConcurrentCommandRetry;
import com.ssafy.scope.common.IdempotentCommands;
import com.ssafy.scope.draft.DraftDtos;
import com.ssafy.scope.draft.DraftHash;
import com.ssafy.scope.notification.persistence.NotificationMapper;
import com.ssafy.scope.posting.PostingDtos;
import com.ssafy.scope.posting.PostingMapper;
import com.ssafy.scope.posting.PostingService;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockHttpServletRequest;
import tools.jackson.databind.json.JsonMapper;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

class LifecycleServiceTest {
    @Test
    void identicalRevisionReturnsCurrentPostingWithoutChangingRecruitmentState() {
        var json = JsonMapper.builder().build();
        var hashes = new DraftHash(json);
        var access = mock(MatchingAccess.class);
        var rows = mock(LifecycleMapper.class);
        var postings = mock(PostingMapper.class);
        var notifications = mock(NotificationMapper.class);
        var commands = mock(IdempotentCommands.class);
        var postingService = new PostingService(null, null, null, postings, null, hashes, json);
        var lifecycle = new LifecycleService(notifications, access, null, rows, postings, postingService,
                null, null, null, null, commands, hashes, json);
        var controller = new LifecycleController(lifecycle, new ConcurrentCommandRetry());

        var item = new LifecycleDtos.PostingItem("menu", DraftDtos.Kind.FEATURE, DraftDtos.Audience.CUSTOMER,
                "메뉴 소개", "메뉴와 가격 표시", DraftDtos.State.KNOWN);
        var savedItem = new DraftDtos.ItemView("draft-menu", item.itemKey(), item.kind(), item.audience(),
                item.title(), item.text(), item.state());
        var input = new LifecycleDtos.RevisePosting(2L, "25", "공고 제목", "공고 설명", List.of(item),
                DraftDtos.BudgetMode.NEGOTIABLE, null, DraftDtos.DeadlineMode.NEGOTIABLE, null);
        var snapshot = new PostingDtos.Snapshot("posting-public-v1", 1, "draft-hash", input.title(), input.brief(),
                List.of(savedItem), input.budgetMode(), null, input.deadlineMode(), null);
        var now = LocalDateTime.of(2026, 12, 17, 10, 0);
        String snapshotHash = hashes.canonical(snapshot);
        String snapshotJson = json.writeValueAsString(snapshot);
        var savedRow = new PostingMapper.Row(12, 7, 25, 1, 2, "OPEN", "공고주", input.title(), "WEB", "NEW",
                "NEGOTIABLE", null, "NEGOTIABLE", null, now.plusDays(1), snapshotHash, snapshotJson);
        var savedItemRow = new PostingMapper.ItemRow(32, item.itemKey(), item.kind().name(), item.audience().name(),
                item.title(), item.text(), "KNOWN", "INCLUDED");

        when(access.actor(true)).thenReturn(new Member(7, "owner", "공고주", "", "USER", "ACTIVE", 1));
        when(access.posting(12L, 7L, false)).thenReturn(new MatchingMapper.Posting(
                12, 7, 25, 2, "OPEN", false, now.plusDays(1), now));
        when(rows.postingRevision(12, 25)).thenReturn(new LifecycleMapper.PostingRevision(25, 1, snapshotHash, snapshotJson));
        when(postings.owned(12, 7)).thenReturn(savedRow);
        when(postings.items(25)).thenReturn(List.of(savedItemRow));
        when(commands.run(eq(7L), eq("POSTING_REVISE"), eq("save"), eq(List.of(12L, input)),
                eq(PostingDtos.Detail.class), any())).thenAnswer(invocation ->
                        invocation.<Supplier<PostingDtos.Detail>>getArgument(5).get());

        var response = controller.revise(12, input, "save", new MockHttpServletRequest());

        assertEquals(HttpStatus.OK, response.getStatusCode());
        var detail = response.getBody().data();
        assertEquals("25", detail.postingRevisionId());
        assertEquals(1, detail.revisionNo());
        assertEquals(2, detail.rowVersion());
        assertEquals(snapshotHash, detail.snapshotHash());
        assertEquals(now.plusDays(1).atOffset(ZoneOffset.UTC), detail.recruitDeadline());
        verify(rows).activeSelection(12);
        verify(rows).postingWorkspaces(12);
        verify(rows).postingRevision(12, 25);
        verifyNoMoreInteractions(rows);
        verify(postings).owned(12, 7);
        verify(postings).items(25);
        verifyNoMoreInteractions(postings);
        verifyNoInteractions(notifications);
    }
}
