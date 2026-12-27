package com.ssafy.scope.agreement;

import com.ssafy.scope.draft.DraftHash;
import com.ssafy.scope.review.ReviewAccess;
import java.time.LocalDate;
import java.time.Clock;
import java.time.ZoneId;
import java.util.Map;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Capture and recheck in separate existing service transactions. No DB writes. */
@Service @Profile("db")
@ConditionalOnProperty(prefix="app.contract-intelligence", name="enabled", havingValue="true")
public class ContractIntelligencePreviewService {
    private final ContractIntelligenceBasisService basis;
    private final ContractIntelligenceHttpClient client;
    private final JsonMapper json;
    private final DraftHash hashes;
    private final String snapshot;
    private final String dailyFile;
    private final Clock reviewClock;
    private final String demoLawDate;

    static String legalDate(String demoDate, String address, LocalDate today) {
        if (demoDate.isEmpty()) return today.toString();
        if (!"127.0.0.1".equals(address) || !demoDate.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}")
                || LocalDate.parse(demoDate).isAfter(today))
            throw new IllegalArgumentException("Invalid local demo legal date");
        return demoDate;
    }

    public ContractIntelligencePreviewService(ContractIntelligenceBasisService basis,ContractIntelligenceHttpClient client,
            JsonMapper json,DraftHash hashes,@Value("${CONTRACT_AI_SNAPSHOT_SHA256:}") String snapshot,
            @Value("${CONTRACT_AI_DEMO_LAW_DATE:}") String demoLawDate,
            @Value("${server.address:}") String address,
            @Qualifier("contractReviewClock") ObjectProvider<Clock> clocks,
            @Value("${CONTRACT_AI_DAILY_FILE:}") String dailyFile){
        this.dailyFile=dailyFile;
        if (!dailyFile.isEmpty() && !demoLawDate.isEmpty())
            throw new IllegalArgumentException("Daily verification and a fixed demo date cannot be combined");
        this.reviewClock=clocks.getIfAvailable(Clock::systemUTC).withZone(ZoneId.of("Asia/Seoul"));
        legalDate(demoLawDate, address, LocalDate.now(reviewClock));
        this.demoLawDate=demoLawDate;
        if(!snapshot.matches("[a-f0-9]{64}"))throw new IllegalArgumentException("Missing verified legal snapshot pin");
        this.basis=basis;this.client=client;this.json=json;this.hashes=hashes;this.snapshot=snapshot;
    }
    public JsonNode preview(long workspace,long revision,long version,long epoch,String hash){
        return execute(workspace,revision,version,epoch,hash,"PREVIEW_ONLY");
    }
    public JsonNode payment(long workspace,long revision,long version,long epoch,String hash,boolean start){
        return execute(workspace,revision,version,epoch,hash,start?"PAYMENT_START":"PAYMENT_POLL");
    }
    public JsonNode clause(long workspace,long revision,long version,long epoch,String hash,String topic,boolean start){
        if(!ContractIntelligenceResponseValidator.CLAUSES.containsKey(topic)) throw new IllegalArgumentException();
        return execute(workspace,revision,version,epoch,hash,topic+(start?"_START":"_POLL"));
    }
    private JsonNode execute(long workspace,long revision,long version,long epoch,String hash,String operation){
        boolean clause=!operation.equals("PREVIEW_ONLY") && !operation.startsWith("PAYMENT_");
        var initial=basis.captureReview(workspace,revision,version,epoch,hash,clause);
        var requestDay=LocalDate.now(reviewClock);
        var asOf=demoLawDate.isEmpty() ? requestDay.toString() : demoLawDate;
        var envelope=new java.util.LinkedHashMap<String,Object>(Map.of("schemaVersion","contract-intelligence-handoff-v1",
                "requestId",UUID.randomUUID().toString(),"task","CONTRACT_INTELLIGENCE","operation",operation,
                "asOfKst",asOf,"basis",initial.basis()));
        if (!initial.clarifications().isEmpty()) envelope.put("clarifications",initial.clarifications());
        var body=json.writeValueAsBytes(envelope);
        var request=json.readTree(body);String sha=hashes.shaBytes(body);
        var answer=client.preview(body,sha);
        var checked=new ContractIntelligenceResponseValidator(json,dailyFile).validate(answer,request,sha,snapshot);
        var current=basis.captureReview(workspace,revision,version,epoch,hash,clause);
        if(!hashes.canonical(initial).equals(hashes.canonical(current))
                || !requestDay.equals(LocalDate.now(reviewClock)))throw ReviewAccess.stale();
        return ContractReviewEdits.attach(checked,initial.basis().savedTerms());
    }
}
