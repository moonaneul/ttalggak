package com.ssafy.scope.agreement;

import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import tools.jackson.databind.JsonNode;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = "spring.profiles.active=db")
@EnabledIfEnvironmentVariable(named = "RUN_DOCUMENT_INTEGRATION", matches = "true")
@DirtiesContext
class DocumentHttpIntegrationTest extends AgreementFlowFixture {
    private static final byte[] TEXT = "도서관 예약 서비스 요구사항\n운영시간을 안내해 주세요.\n".getBytes(StandardCharsets.UTF_8);

    @Test
    void workspaceShareControlsVisibilityAndDownloads() throws Exception {
        var flow = flow();
        var owner = flow.c().owner();
        var recipient = flow.c().developer();
        var outsider = member();
        String workspace = flow.offer().path("workspaceId").asText();
        String path = "/workspaces/" + workspace + "/documents";
        String uploadKey = key();
        error(upload(owner, path, "requirements.txt", TEXT, uploadKey, false, false), 403, "CSRF_INVALID");
        var document = created(upload(owner, path, "requirements.txt", TEXT, uploadKey, false, true));
        var replay = created(upload(owner, path, "requirements.txt", TEXT, uploadKey, false, true));
        error(upload(owner, path, "changed.txt", TEXT, uploadKey, false, true), 409, "IDEMPOTENCY_CONFLICT");
        assertEquals(document.path("documentId"), replay.path("documentId"));
        assertEquals(HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(TEXT)), document.path("sha256").asText());
        assertFalse(document.has("objectKey"));
        assertFalse(document.path("shareEnabled").asBoolean());
        assertEquals(1, list(owner, path).size());
        assertTrue(list(recipient, path).isEmpty());
        assertHidden(recipient, document);
        assertDownload(owner, document, TEXT, "text/plain");

        error(grant(recipient, document, workspace, true, false), 404, "RESOURCE_NOT_FOUND");
        error(grant(owner, document, workspace, true, true), 400, "VALIDATION_FAILED");
        ok(grant(owner, document, workspace, true, false));
        assertEquals(document.path("documentId"), list(recipient, path).get(0).path("documentId"));
        assertDownload(recipient, document, TEXT, "text/plain");
        error(outsider.call("GET", path, null, null, false), 404, "RESOURCE_NOT_FOUND");
        assertHidden(outsider, document);

        ok(grant(owner, document, workspace, false, false));
        assertTrue(list(recipient, path).isEmpty());
        assertHidden(recipient, document);
        assertDownload(owner, document, TEXT, "text/plain");

        ok(grant(owner, document, workspace, true, false));
        jdbc.update("UPDATE document_grants SET retained_basis=1 WHERE workspace_id=? AND document_id=?",
            Long.parseLong(workspace), document.path("documentId").asLong());
        error(grant(owner, document, workspace, false, false), 409, "STATE_CONFLICT");
        jdbc.update("DELETE FROM workspace_members WHERE workspace_id=? AND member_id=?", Long.parseLong(workspace), recipient.id);
        assertHidden(recipient, document);
    }

    @Test
    void draftDocumentCanOnlyBeSharedInItsOriginWorkspace() throws Exception {
        var owner = member();
        var recipient = member();
        var unrelatedDraft = createDraft(owner);
        var draft = createDraft(owner);
        String path = "/drafts/" + draft.path("draftId").asText() + "/documents";
        var bytes = pdf();
        var document = created(upload(owner, path, "design.pdf", bytes, key(), true, true));
        assertEquals(document.path("documentId"), list(owner, path).get(0).path("documentId"));
        error(recipient.call("GET", path, null, null, false), 404, "RESOURCE_NOT_FOUND");
        assertHidden(recipient, document);
        String otherWorkspace = acceptDirect(owner, recipient, unrelatedDraft);
        String workspace = acceptDirect(owner, recipient, draft);

        assertEquals(document.path("documentId"), list(owner, "/workspaces/" + workspace + "/documents").get(0).path("documentId"));
        assertTrue(list(owner, "/workspaces/" + otherWorkspace + "/documents").isEmpty());
        error(grant(owner, document, otherWorkspace, true, false), 404, "RESOURCE_NOT_FOUND");
        error(upload(owner, path, "another.txt", TEXT, key(), false, true), 409, "STATE_CONFLICT");

        var share = grant(owner, document, workspace, true, true);
        ok(share);
        assertTrue(data(share).path("aiAllowed").asBoolean());
        assertDownload(recipient, document, bytes, "application/pdf");
        assertTrue(list(recipient, "/workspaces/" + otherWorkspace + "/documents").isEmpty());
        assertFalse(list(recipient, "/workspaces/" + workspace + "/documents").get(0).path("ownerAiAllowed").asBoolean());
    }

    @Test
    void libraryOwnerSharesOnlyThePdfWithoutGrantingAiAccess() throws Exception {
        var owner = member();
        var recipient = member();
        var outsider = member();
        var draft = createDraft(owner);
        String path = "/drafts/" + draft.path("draftId").asText() + "/documents";
        var bytes = pdf();
        var design = created(upload(owner, path, "design.pdf", bytes, key(), false, true, "application/pdf"));
        var notes = created(upload(owner, path, "notes.txt", TEXT, key(), false, true, "text/plain; charset=UTF-8"));
        assertEquals(2, list(owner, path).size());
        for (var actor : List.of(recipient, outsider)) {
            assertHidden(actor, design);
            assertHidden(actor, notes);
        }
        String workspace = acceptDirect(owner, recipient, draft);
        String shared = "/workspaces/" + workspace + "/documents";
        assertTrue(list(recipient, shared).isEmpty());
        var granted = grant(owner, design, workspace, true, false);
        ok(granted);
        assertFalse(data(granted).path("aiAllowed").asBoolean(true));
        var visible = list(recipient, shared);
        assertEquals(1, visible.size());
        assertEquals(design.path("documentId"), visible.get(0).path("documentId"));
        assertEquals(HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)), visible.get(0).path("sha256").asText());
        assertDownload(recipient, design, bytes, "application/pdf");
        assertDownload(owner, notes, TEXT, "text/plain");
        assertHidden(recipient, notes);
        assertHidden(outsider, design);
        assertHidden(outsider, notes);
    }

    @Test
    void declaredTypeAndEncodingMustAgreeWithTheUploadedBytes() throws Exception {
        var owner = member();
        String path = "/drafts/" + createDraft(owner).path("draftId").asText() + "/documents";
        error(upload(owner, path, "design.pdf", pdf(), key(), false, true, "text/plain"), 415, "UNSUPPORTED_DOCUMENT");
        error(upload(owner, path, "notes.txt", TEXT, key(), false, true, "application/pdf"), 415, "UNSUPPORTED_DOCUMENT");
        error(upload(owner, path, "renamed.txt", pdf(), key(), false, true), 415, "UNSUPPORTED_DOCUMENT");
        error(upload(owner, path, "encoding.txt", new byte[]{(byte) 0xc3, 0x28}, key(), false, true), 415, "UNSUPPORTED_DOCUMENT");
        assertTrue(list(owner, path).isEmpty());
        byte[] limit = new byte[10 * 1024 * 1024];
        java.util.Arrays.fill(limit, (byte) 'a');
        var valid = created(upload(owner, path, "limit.txt", limit, key(), false, true, "text/plain"));
        assertDownload(owner, valid, limit, "text/plain");
        assertEquals(1, list(owner, path).size());
    }

    @Test
    void rejectsInvalidNamesTypesAndOversizedFilesWithoutSaving() throws Exception {
        var owner = member();
        String path = "/drafts/" + createDraft(owner).path("draftId").asText() + "/documents";
        error(upload(owner, path, "../unsafe.txt", TEXT, null, false, true), 400, "VALIDATION_FAILED");
        error(upload(owner, path, "empty.txt", new byte[0], null, false, true), 400, "VALIDATION_FAILED");
        error(upload(owner, path, "fake.pdf", "%PDF-1.7\ninvalid".getBytes(StandardCharsets.UTF_8), null, false, true),
            415, "UNSUPPORTED_DOCUMENT");
        error(upload(owner, path, "binary.txt", new byte[]{'a', 0, 'b'}, null, false, true), 415, "UNSUPPORTED_DOCUMENT");
        error(upload(owner, path, "script.html", TEXT, null, false, true), 415, "UNSUPPORTED_DOCUMENT");
        error(upload(owner, path, "large.txt", new byte[(10 * 1024 * 1024) + 1], null, false, true), 413, "DOCUMENT_TOO_LARGE");
        assertTrue(list(owner, path).isEmpty());
    }

    private HttpResponse<String> upload(Browser browser, String path, String name, byte[] bytes, String uploadKey,
                                        boolean ownerAi, boolean csrf) throws Exception {
        return upload(browser, path, name, bytes, uploadKey, ownerAi, csrf, "application/octet-stream");
    }

    private HttpResponse<String> upload(Browser browser, String path, String name, byte[] bytes, String uploadKey,
                                        boolean ownerAi, boolean csrf, String contentType) throws Exception {
        String boundary = "test-" + key();
        String prefix = "--" + boundary + "\r\nContent-Disposition: form-data; name=\"ownerAiAllowed\"\r\n\r\n" + ownerAi
            + "\r\n--" + boundary + "\r\nContent-Disposition: form-data; name=\"file\"; filename=\"" + name
            + "\"\r\nContent-Type: " + contentType + "\r\n\r\n";
        String suffix = "\r\n--" + boundary + "--\r\n";
        var sender = HttpRequest.newBuilder(uri(path)).timeout(Duration.ofSeconds(20))
            .header("Content-Type", "multipart/form-data; boundary=" + boundary);
        if (csrf) sender.header("X-CSRF-TOKEN", browser.token);
        if (uploadKey != null) sender.header("Idempotency-Key", uploadKey);
        return browser.http.send(sender.POST(HttpRequest.BodyPublishers.ofByteArrays(List.of(
            prefix.getBytes(StandardCharsets.UTF_8), bytes, suffix.getBytes(StandardCharsets.UTF_8)))).build(),
            HttpResponse.BodyHandlers.ofString());
    }

    private JsonNode createDraft(Browser owner) throws Exception {
        var reply = owner.call("POST", "/drafts", Map.of("title", "테스트 의뢰 초안", "brief", "테스트 의뢰 초안 설명",
            "budgetMode", "NEGOTIABLE", "deadlineMode", "NEGOTIABLE", "items", List.of(
                Map.of("kind", "FEATURE", "audience", "CUSTOMER", "title", "도서관 예약", "text", "운영시간을 표시합니다.", "state", "KNOWN"))),
            key(), true);
        ok(reply);
        return data(reply);
    }

    private String acceptDirect(Browser owner, Browser developer, JsonNode draft) throws Exception {
        var invitation = created(owner.call("POST", "/drafts/" + draft.path("draftId").asText() + "/direct-invitations",
            Map.of("developerLoginId", jdbc.queryForObject("SELECT login_id FROM members WHERE id=?", String.class, developer.id),
                "expectedDraftVersion", draft.path("rowVersion").asLong(), "scopeHash", draft.path("scopeHash").asText()), key(), true));
        var response = developer.call("POST", "/invitations/" + invitation.path("invitationId").asText() + "/accept",
            Map.of("snapshotHash", invitation.path("snapshotHash").asText()), key(), true);
        ok(response);
        return data(response).path("workspaceId").asText();
    }

    private JsonNode created(HttpResponse<String> response) {
        assertEquals(201, response.statusCode(), response.body());
        return data(response);
    }

    private JsonNode list(Browser browser, String path) throws Exception {
        var response = browser.call("GET", path, null, null, false);
        ok(response);
        return data(response).path("items");
    }

    private HttpResponse<String> grant(Browser browser, JsonNode document, String workspace, boolean shared, boolean ai) throws Exception {
        return browser.call("PUT", "/documents/" + document.path("documentId").asText() + "/grants/" + workspace,
            Map.of("shareEnabled", shared, "aiAllowed", ai), null, true);
    }

    private String contentPath(JsonNode document) {
        return "/documents/" + document.path("documentId").asText() + "/content";
    }

    private URI uri(String path) {
        return URI.create("http://127.0.0.1:" + port + "/api/v1" + path);
    }

    private void assertHidden(Browser browser, JsonNode document) throws Exception {
        error(browser.call("GET", contentPath(document), null, null, false), 404, "RESOURCE_NOT_FOUND");
    }

    private void assertDownload(Browser browser, JsonNode document, byte[] expected, String mime) throws Exception {
        var response = browser.http.send(HttpRequest.newBuilder(uri(contentPath(document))).GET().build(),
            HttpResponse.BodyHandlers.ofByteArray());
        assertEquals(200, response.statusCode());
        assertArrayEquals(expected, response.body());
        assertEquals(mime, response.headers().firstValue("Content-Type").orElseThrow());
        assertTrue(response.headers().firstValue("Content-Disposition").orElseThrow().startsWith("attachment;"));
        assertTrue(response.headers().firstValue("Cache-Control").orElseThrow().contains("no-store"));
        assertEquals("nosniff", response.headers().firstValue("X-Content-Type-Options").orElseThrow());
    }

    private static byte[] pdf() {
        String prefix = "%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n";
        int secondObject = prefix.length();
        prefix += "2 0 obj\n<< /Type /Pages /Count 0 /Kids [] >>\nendobj\n";
        String xref = String.format(java.util.Locale.ROOT, "xref\n0 3\n0000000000 65535 f \n0000000009 00000 n \n%010d 00000 n \n", secondObject);
        return (prefix + xref + "trailer\n<< /Size 3 /Root 1 0 R >>\nstartxref\n" + prefix.length() + "\n%%EOF\n")
            .getBytes(StandardCharsets.US_ASCII);
    }
}
