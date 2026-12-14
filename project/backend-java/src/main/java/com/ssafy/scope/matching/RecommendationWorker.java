package com.ssafy.scope.matching;
import com.ssafy.scope.consultation.AiConsultHttpClient;
import org.springframework.context.annotation.Profile;import org.springframework.stereotype.Component;import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;import org.springframework.boot.context.event.ApplicationReadyEvent;import org.springframework.context.event.EventListener;import org.springframework.scheduling.annotation.Scheduled;
@Component @Profile("db") @ConditionalOnProperty(prefix="app.ai",name={"worker.enabled","recommend-worker.enabled"},havingValue="true",matchIfMissing=true)
public class RecommendationWorker {
    private volatile boolean ready=false;private final RecommendationMapper runs;private final RecommendationService service;private final AiConsultHttpClient http;private final RecommendResponseValidator validator;
    public RecommendationWorker(RecommendationMapper runs,RecommendationService service,AiConsultHttpClient http,RecommendResponseValidator validator){this.runs=runs;this.service=service;this.http=http;this.validator=validator;}
    @EventListener(ApplicationReadyEvent.class) public void recover(){service.recover();ready=true;}
    @Scheduled(fixedDelayString="${app.ai.dispatch-delay-ms:250}",initialDelayString="${app.ai.worker-initial-delay-ms:1000}") public void dispatch(){
        if(!ready)return;Long id=runs.nextPending();if(id==null)return;
        try{
            var claimed=service.claim(id);if(claimed==null)return;
            AiConsultHttpClient.Reply reply;
            try{reply=http.execute(claimed.body(),claimed.hash());if(reply.modelName()!=null)runs.recordInference(id,reply.modelName());}catch(AiConsultHttpClient.CallFailure ex){service.finish(id,null,ex.code);return;}
            int status=reply.httpStatus();
            if(status!=200&&status!=502&&status!=503&&status!=504){service.finish(id,null,"MODEL_UNAVAILABLE");return;}
            RecommendResponseValidator.Validated value;
            try{value=validator.validate(reply.body(),claimed.request());}catch(RuntimeException ex){service.finish(id,null,"AI_OUTPUT_INVALID");return;}
            String code=value.failureCode();
            boolean consistent=switch(status){
                case 200 -> code==null;
                case 502 -> "OUTPUT_INVALID".equals(code);
                case 504 -> "MODEL_TIMEOUT".equals(code);
                default -> "MODEL_UNAVAILABLE".equals(code)||"MODEL_NOT_CONFIGURED".equals(code);
            };
            if(!consistent||status==502){service.finish(id,null,"AI_OUTPUT_INVALID");return;}
            service.finish(id,value,null);
        }
        catch(RuntimeException ex){try{service.failStorage(id);}catch(RuntimeException ignored){}org.slf4j.LoggerFactory.getLogger(getClass()).warn("Recommendation worker failed runId={} type={}",id,ex.getClass().getSimpleName());}
    }
}
