package com.ssafy.scope.document;

import com.ssafy.scope.auth.SessionActor;
import com.ssafy.scope.common.ApiErrors;
import com.ssafy.scope.common.ApiExceptionHandler;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import com.ssafy.scope.common.ApiException;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.mock.web.MockMultipartHttpServletRequest;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import tools.jackson.databind.json.JsonMapper;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class DocumentPolicyTest {
    private static MockMultipartFile file(String name, String type, String content) {
        return new MockMultipartFile("file", name, type, content.getBytes(StandardCharsets.UTF_8));
    }

    private static void reject(MockMultipartFile file, int status) {
        assertEquals(status, assertThrows(ApiException.class, () -> DocumentFormat.read(file)).status);
    }

    @Test void verifiesBoundsAndEncoding() {
        reject(file("a.txt", "text/plain", "1234567"), 400);
        assertEquals(8, DocumentFormat.read(file("a.txt", "text/plain; charset=UTF-8", "12345678")).bytes().length);
        reject(file("a.txt", null, "\uFEFF          "), 415);
        reject(new MockMultipartFile("file", "x.txt", "text/plain", new byte[8]), 415);
        reject(new MockMultipartFile("file", "x.txt", "text/plain", new byte[]{-1,1,2,3,4,5,6,7}), 415);
        byte[] data = new byte[DocumentStorage.LIMIT];
        Arrays.fill(data, (byte)'x');
        assertEquals(data.length, DocumentFormat.read(new MockMultipartFile("file", "x.TXT", null, data)).bytes().length);
        reject(new MockMultipartFile("file", "x.txt", null, new byte[data.length + 1]), 413);
    }

    @Test void verifiesMediaTypeAndStructure() {
        String prefix = "%PDF-1.4\n1 0 obj\n<<>>\nendobj\n";
        String pdf = prefix + "xref\n0 1\n0000000000 65535 f \ntrailer\n<< /Size 1 >>\nstartxref\n" + prefix.length() + "\n%%EOF\n";
        assertEquals("application/pdf", DocumentFormat.read(file("a.pdf", "application/octet-stream", pdf)).mime());
        reject(file("a.txt", "text/plain", pdf), 415);
        reject(file("a.pdf", "text/plain", pdf), 415);
        reject(file("a.pdf", "application/pdf", "%PDF-1.4\ninvalid"), 415);
        reject(file("x.txt", "image/png", "abcdefgh"), 415);
        reject(file("x.txt.exe", "text/plain", "abcdefgh"), 415);
        reject(file("../x.txt", "text/plain", "abcdefgh"), 400);
    }

    @Test void requiresOneFileEvenForRepeatedNames() {
        var request = new MockMultipartHttpServletRequest();
        request.addFile(file("one.txt", null, "abcdefgh"));
        DocumentController.requireSingleFile(request);
        request.addFile(file("two.txt", null, "abcdefgh"));
        assertThrows(ApiException.class, () -> DocumentController.requireSingleFile(request));
    }

    @Test void bothRoutesRejectExtraFilesBeforeSaving() throws Exception {
        var service = mock(DocumentService.class);
        var mvc = MockMvcBuilders.standaloneSetup(new DocumentController(service))
            .setControllerAdvice(new ApiExceptionHandler()).build();
        for (var path : List.of("/api/v1/drafts/1/documents", "/api/v1/workspaces/2/documents")) {
            mvc.perform(multipart(path).file(file("one.txt", "text/plain", "abcdefgh"))
                .file(new MockMultipartFile("extra", "two.txt", "text/plain", new byte[8])))
                .andExpect(status().isBadRequest());
            verifyNoInteractions(service);
            var single = file("one.txt", "text/plain", "abcdefgh");
            mvc.perform(multipart(path).file(single)).andExpect(status().isCreated());
            if (path.contains("/drafts/")) verify(service).uploadToDraft(1L, single, false, null);
            else verify(service).uploadToWorkspace(2L, single, false, null);
            clearInvocations(service);
        }
    }

    @AfterEach void reset() { SecurityContextHolder.clearContext(); }

    private MockHttpServletResponse send(UploadLimitFilter filter, long user, String path, String mime) throws Exception {
        var request = new MockHttpServletRequest("POST", path);
        request.setContentType(mime);
        var response = new MockHttpServletResponse();
        SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(
            new SessionActor(user, 1, "USER"), null, List.of()));
        filter.doFilter(request, response, (req, res) -> response.setStatus(201));
        return response;
    }

    @Test void rollingLimitAcrossTargetsWithExpiryAndIsolation() throws Exception {
        var clock = mock(Clock.class);
        var filter = new UploadLimitFilter(new ApiErrors(JsonMapper.builder().build()), clock);
        String path = "/api/v1/drafts/1/documents";
        String type = "multipart/form-data; boundary=sample";
        for (int i = 0; i < 10; i++) assertEquals(201, send(filter, 1, path, type).getStatus());
        when(clock.millis()).thenReturn(59_999L);
        var blocked = send(filter, 1, "/api/v1/workspaces/2/documents", type);
        assertEquals(429, blocked.getStatus());
        assertEquals("1", blocked.getHeader("Retry-After"));
        assertEquals(201, send(filter, 1, "/api/v1/drafts", "application/json").getStatus());
        assertEquals(201, send(filter, 2, path, type).getStatus());
        when(clock.millis()).thenReturn(60_000L);
        assertEquals(201, send(filter, 1, path, type).getStatus());
    }
}
