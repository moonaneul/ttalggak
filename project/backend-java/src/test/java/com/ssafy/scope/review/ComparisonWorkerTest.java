package com.ssafy.scope.review;

import com.ssafy.scope.consultation.AiConsultHttpClient;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import tools.jackson.databind.json.JsonMapper;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class ComparisonWorkerTest {
    private static final long RUN_ID = 22;
    private final ComparisonMapper runs = mock(ComparisonMapper.class);
    private final ComparisonService service = mock(ComparisonService.class);
    private final AiConsultHttpClient client = mock(AiConsultHttpClient.class);
    private final ComparisonResponseValidator validator = mock(ComparisonResponseValidator.class);
    private final ComparisonWorker worker = new ComparisonWorker(runs, service, client, validator);
    private final ComparisonService.Claimed claim = new ComparisonService.Claimed(
            RUN_ID, new byte[]{1}, "request-hash", JsonMapper.builder().build().createObjectNode());
    private final byte[] response = new byte[]{2};

    @BeforeEach
    void startWorker() {
        worker.recover();
        when(runs.nextPending()).thenReturn(RUN_ID);
        when(service.claim(RUN_ID)).thenReturn(claim);
    }

    @ParameterizedTest
    @CsvSource({"422, INVALID_REQUEST", "502, OUTPUT_INVALID", "504, MODEL_TIMEOUT"})
    void keepsTheValidatedCompareFailure(int status, String code) throws Exception {
        when(client.execute(claim.bytes(), claim.hash())).thenReturn(new AiConsultHttpClient.Reply(status, response));
        var failure = new ComparisonResponseValidator.Validated(null, code);
        when(validator.validate(response, claim.request())).thenReturn(failure);

        worker.dispatch();

        verify(service).finish(RUN_ID, failure, null, null);
    }

    @ParameterizedTest
    @CsvSource({"200, MODEL_TIMEOUT", "504, "})
    void rejectsResponsesWhoseHttpStatusContradictsTheEnvelope(int status, String failureCode) throws Exception {
        when(client.execute(claim.bytes(), claim.hash())).thenReturn(new AiConsultHttpClient.Reply(status, response));
        when(validator.validate(response, claim.request()))
                .thenReturn(new ComparisonResponseValidator.Validated(null, failureCode));

        worker.dispatch();

        verify(service).finish(RUN_ID, null, "AI_OUTPUT_INVALID", null);
    }

    @Test
    void passesModelToValidatedCompletion() throws Exception {
        when(client.execute(claim.bytes(), claim.hash())).thenReturn(new AiConsultHttpClient.Reply(200, response, "fixture:4b"));
        var validated = new ComparisonResponseValidator.Validated(claim.request(), null);
        when(validator.validate(response, claim.request())).thenReturn(validated);
        worker.dispatch();
        verify(service).finish(RUN_ID, validated, null, "fixture:4b");
    }

    @Test
    void treatsUnexpectedServiceStatusAsUnavailable() throws Exception {
        when(client.execute(claim.bytes(), claim.hash())).thenReturn(new AiConsultHttpClient.Reply(500, response));

        worker.dispatch();

        verify(service).finish(RUN_ID, null, "MODEL_UNAVAILABLE", null);
        verifyNoInteractions(validator);
    }
}
