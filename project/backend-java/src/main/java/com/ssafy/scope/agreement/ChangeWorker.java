package com.ssafy.scope.agreement;
import com.ssafy.scope.consultation.AiConsultHttpClient;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Component;import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;import org.springframework.boot.context.event.ApplicationReadyEvent;import org.springframework.context.event.EventListener;import org.springframework.scheduling.annotation.Scheduled;
@Component @Profile("db") @ConditionalOnProperty(prefix="app.ai",name={"worker.enabled","change-worker.enabled"},havingValue="true",matchIfMissing=true)
public class ChangeWorker {
    private volatile boolean ready=false;private final ChangeRunMapper runs;private final ChangeAnalysisService service;private final AiConsultHttpClient http;private final ChangeResponseValidator validator;
    public ChangeWorker(ChangeRunMapper runs,ChangeAnalysisService service,AiConsultHttpClient http,ChangeResponseValidator validator){this.runs=runs;this.service=service;this.http=http;this.validator=validator;}
    @EventListener(ApplicationReadyEvent.class) public void recover(){service.recover();ready=true;}
    @Scheduled(fixedDelayString="${app.ai.dispatch-delay-ms:250}",initialDelayString="${app.ai.worker-initial-delay-ms:1000}") public void dispatch(){
        if(!ready)return;Long id=runs.nextPending();if(id==null)return;
        try{
            var claimed=service.claim(id);if(claimed==null)return;
            AiConsultHttpClient.Reply reply;
            try{reply=http.execute(claimed.bytes(),claimed.hash());}catch(AiConsultHttpClient.CallFailure ex){service.finish(id,null,ex.code,null);return;}
            if (!reply.canContainV3Envelope()) {
                service.finish(id, null, "MODEL_UNAVAILABLE",null);
                return;
            }
            ChangeResponseValidator.Validated value;
            try{value=validator.validate(reply.body(),claimed.request());}catch(RuntimeException ex){service.finish(id,null,"AI_OUTPUT_INVALID",null);return;}
            if (!reply.statusMatchesV3Outcome(value.failureCode())) {
                service.finish(id, null, "AI_OUTPUT_INVALID",null);
                return;
            }
            service.finish(id,value,null,reply.modelName());
        }
        catch(RuntimeException ex){try{service.failStorage(id);}catch(RuntimeException ignored){}org.slf4j.LoggerFactory.getLogger(getClass()).warn("Change worker failed runId={} type={}",id,ex.getClass().getSimpleName());}
    }
}
