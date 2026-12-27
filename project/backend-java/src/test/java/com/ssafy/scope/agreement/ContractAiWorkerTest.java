package com.ssafy.scope.agreement;

import com.ssafy.scope.consultation.AiConsultHttpClient;
import com.ssafy.scope.consultation.ConsultResponseValidator;
import com.ssafy.scope.consultation.ConsultationMapper;
import com.ssafy.scope.consultation.ConsultationTransactions;
import com.ssafy.scope.consultation.ConsultationWorker;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ContractAiWorkerTest {
    private static final long RUN_ID = 22;
    private static final String HASH = "request-hash";
    private final byte[] body = {1};
    private final byte[] response = {2};
    private final JsonNode request = JsonMapper.builder().build().createObjectNode();
    private final AiConsultHttpClient http = mock(AiConsultHttpClient.class);

    @ParameterizedTest
    @CsvSource({"422, INVALID_REQUEST", "502, OUTPUT_INVALID", "504, MODEL_TIMEOUT", "200, MODEL_TIMEOUT"})
    void consultationHandlesV3Failure(int status, String code) {
        var rows = mock(ConsultationMapper.class);
        var transactions = mock(ConsultationTransactions.class);
        var validator = mock(ConsultResponseValidator.class);
        var worker = new ConsultationWorker(rows, transactions, http, validator);
        var failure = new ConsultResponseValidator.Validated(null, code);
        when(rows.nextPending()).thenReturn(RUN_ID);
        when(transactions.claim(RUN_ID)).thenReturn(new ConsultationTransactions.Claimed(RUN_ID, body, HASH, request));
        when(http.execute(body, HASH)).thenReturn(new AiConsultHttpClient.Reply(status, response));
        when(validator.validate(response, request)).thenReturn(failure);

        worker.recover();
        worker.dispatch();

        if (status == 200) {
            verify(transactions).finish(RUN_ID, null, "AI_OUTPUT_INVALID", null);
        } else {
            verify(transactions).finish(RUN_ID, failure, null, null);
        }
    }

    @ParameterizedTest
    @CsvSource({"422, INVALID_REQUEST", "200, MODEL_TIMEOUT"})
    void changeHandlesV3Failure(int status, String code) {
        var rows = mock(ChangeRunMapper.class);
        var service = mock(ChangeAnalysisService.class);
        var validator = mock(ChangeResponseValidator.class);
        var worker = new ChangeWorker(rows, service, http, validator);
        var failure = new ChangeResponseValidator.Validated(null, code);
        when(rows.nextPending()).thenReturn(RUN_ID);
        when(service.claim(RUN_ID)).thenReturn(new ChangeAnalysisService.Claimed(RUN_ID, body, HASH, request));
        when(http.execute(body, HASH)).thenReturn(new AiConsultHttpClient.Reply(status, response));
        when(validator.validate(response, request)).thenReturn(failure);

        worker.recover();
        worker.dispatch();

        if (status == 200) {
            verify(service).finish(RUN_ID, null, "AI_OUTPUT_INVALID", null);
        } else {
            verify(service).finish(RUN_ID, failure, null, null);
        }
    }

    @ParameterizedTest
    @CsvSource({"422, INVALID_REQUEST", "200, MODEL_TIMEOUT"})
    void reviewGuideHandlesV3Failure(int status, String code) {
        var rows = mock(ReviewGuideMapper.class);
        var service = mock(ReviewGuideService.class);
        var validator = mock(ReviewGuideValidator.class);
        var worker = new ReviewGuideWorker(rows, service, http, validator);
        var failure = new ReviewGuideValidator.Validated(null, code);
        when(rows.nextPending()).thenReturn(RUN_ID);
        when(service.claim(RUN_ID)).thenReturn(new ReviewGuideService.Claimed(RUN_ID, body, HASH, request));
        when(http.execute(body, HASH)).thenReturn(new AiConsultHttpClient.Reply(status, response));
        when(validator.validate(response, request)).thenReturn(failure);

        worker.recover();
        worker.dispatch();

        if (status == 200) {
            verify(service).finish(RUN_ID, null, "AI_OUTPUT_INVALID", null);
        } else {
            verify(service).finish(RUN_ID, failure, null, null);
        }
    }
}
