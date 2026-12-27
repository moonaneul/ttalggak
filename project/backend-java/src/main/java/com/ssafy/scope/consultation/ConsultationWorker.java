package com.ssafy.scope.consultation;
import org.springframework.context.annotation.*;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.*;
import org.springframework.stereotype.Component;
@Configuration @EnableScheduling @Profile("db") class ConsultationScheduling {}
@Component @Profile("db") @ConditionalOnProperty(prefix="app.ai",name={"worker.enabled","consult-worker.enabled"},havingValue="true",matchIfMissing=true)
public class ConsultationWorker {
    private volatile boolean ready=false;
    private final ConsultationMapper runs;private final ConsultationTransactions transactions;private final AiConsultHttpClient http;private final ConsultResponseValidator validator;
    public ConsultationWorker(ConsultationMapper runs,ConsultationTransactions transactions,AiConsultHttpClient http,ConsultResponseValidator validator){this.runs=runs;this.transactions=transactions;this.http=http;this.validator=validator;}
    // Single-instance development worker. Never auto-retry an ambiguous external model call.
    @EventListener(ApplicationReadyEvent.class) public void recover(){transactions.recoverInterrupted();ready=true;}
    @Scheduled(fixedDelayString="${app.ai.dispatch-delay-ms:250}",initialDelayString="${app.ai.worker-initial-delay-ms:1000}")
    public void dispatch(){
        if(!ready)return;Long id=runs.nextPending();if(id==null)return;
        try{
            var claimed=transactions.claim(id);if(claimed==null)return;
            try{
                var reply=http.execute(claimed.body(),claimed.hash());
                if (!reply.canContainV3Envelope()) {
                    transactions.finish(id, null, "MODEL_UNAVAILABLE",null);
                    return;
                }
                var validated=validator.validate(reply.body(),claimed.request());
                if (!reply.statusMatchesV3Outcome(validated.failureCode())) {
                    transactions.finish(id, null, "AI_OUTPUT_INVALID",null);
                    return;
                }
                transactions.finish(id,validated,null,reply.modelName());
            }catch(AiConsultHttpClient.CallFailure ex){transactions.finish(id,null,ex.code,null);}
            catch(RuntimeException ex){transactions.finish(id,null,"AI_OUTPUT_INVALID",null);}
        }catch(RuntimeException ex){org.slf4j.LoggerFactory.getLogger(getClass()).warn("Consultation worker failed runId={} type={}",id,ex.getClass().getSimpleName());}
    }
}
