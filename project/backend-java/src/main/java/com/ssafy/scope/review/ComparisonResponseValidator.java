package com.ssafy.scope.review;
import java.util.*;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
@Component
public class ComparisonResponseValidator {
    public record Validated(JsonNode envelope,String failureCode) {}
    private final JsonMapper json;
    private static final Set<String> ERRORS=Set.of("INVALID_REQUEST","INTERNAL_AUTH_REQUIRED","MODEL_NOT_CONFIGURED","MODEL_TIMEOUT","MODEL_UNAVAILABLE","OUTPUT_INVALID","UNSUPPORTED_VERSION");
    public ComparisonResponseValidator(JsonMapper json){this.json=json;}
    public Validated validate(byte[] bytes,JsonNode request){
        var r=json.readTree(bytes);fields(r,"schema_version","request_id","task","context_echo","status","result","used_source_ids","warnings","error");
        equal(r.get("schema_version"),request.get("schema_version"));equal(r.get("request_id"),request.get("request_id"));literal(r.get("task"),Set.of("COMPARE"));equal(r.get("context_echo"),request.get("context"));
        var allowed=new HashSet<String>();request.path("sources").forEach(s->allowed.add(s.path("source_id").asText()));
        var used=ids(r.get("used_source_ids"));require(allowed.containsAll(used));strings(r.get("warnings"));
        String status=text(r.get("status"),1,20);
        if(status.equals("ERROR")){
            require(r.get("result").isNull());var error=r.get("error");fields(error,"code","message","retryable");String code=literal(error.get("code"),ERRORS);text(error.get("message"),0,Integer.MAX_VALUE);require(error.get("retryable").isBoolean());return new Validated(r,code);
        }
        require(status.equals("OK")&&r.get("error").isNull());var result=r.get("result");fields(result,"findings");array(result.get("findings"));
        var posting=new HashMap<String,JsonNode>();request.path("payload").path("posting").path("items").forEach(i->posting.put(i.path("item_id").asText(),i));var answers=new HashMap<String,JsonNode>();request.path("payload").path("answers").forEach(a->answers.put(a.path("item_id").asText(),a));var seen=new HashSet<String>();
        for(var finding:result.get("findings")){
            fields(finding,"item_id","status","explanation","question","source_ids");String id=text(finding.get("item_id"),1,120);require(seen.add(id)&&posting.containsKey(id));String state=literal(finding.get("status"),Set.of("INCLUDED","EXCLUDED","NEEDS_CONFIRMATION","CONFLICT"));text(finding.get("explanation"),0,Integer.MAX_VALUE);if(!finding.get("question").isNull())text(finding.get("question"),0,Integer.MAX_VALUE);require(used.containsAll(ids(finding.get("source_ids"))));
            // A human clarification proposal is not a revised submission or confirmed contract.
            var item=posting.get(id);
            var answer=answers.get(id);
            // The application and posting contain evidence for multiple items in the same request.
            var revision=request.path("payload").path("application_revision_id").asText();
            for(var ref:ids(finding.get("source_ids"))) {
                if(ref.startsWith("application-") && ref.contains("-item-"))
                    require(answer!=null && ref.equals("application-"+revision+"-item-"+id));
                if(ref.startsWith("posting-") && ref.contains("-item-"))
                    require(item.path("source_ids").valueStream().anyMatch(s -> ref.equals(s.asText())));
            }
            String postingState=item.path("state").asText();
            String answerState=answer==null?"UNANSWERED":answer.path("state").asText();
            boolean explicitlyExcluded=postingState.equals("EXCLUDED")||answerState.equals("EXCLUDED");
            if(state.equals("INCLUDED"))require(postingState.equals("KNOWN")&&answerState.equals("INCLUDED"));
            if(state.equals("EXCLUDED"))require(explicitlyExcluded);
            if(answerState.equals("UNANSWERED"))require(state.equals("NEEDS_CONFIRMATION")||(postingState.equals("EXCLUDED")&&state.equals("EXCLUDED")));
        }
        require(seen.equals(posting.keySet()));return new Validated(r,null);
    }
    private void fields(JsonNode value,String... names){require(value!=null&&value.isObject());Set<String> actual=new HashSet<>();value.properties().forEach(e->actual.add(e.getKey()));require(actual.equals(Set.of(names)));}
    private Set<String> ids(JsonNode value){array(value);var result=new HashSet<String>();for(var x:value)require(result.add(text(x,1,120)));return result;}
    private void strings(JsonNode value){array(value);for(var x:value)text(x,0,Integer.MAX_VALUE);}
    private void array(JsonNode value){require(value!=null&&value.isArray());}
    private String literal(JsonNode value,Set<String> allowed){String t=text(value,1,120);require(allowed.contains(t));return t;}
    private String text(JsonNode value,int min,int max){require(value!=null&&value.isString());String text=value.asText();int length=text.codePointCount(0,text.length());require(length>=min&&length<=max);return text;}
    private void equal(JsonNode a,JsonNode b){require(a!=null&&a.equals(b));}
    private void require(boolean allowed){if(!allowed)throw new IllegalArgumentException("Invalid COMPARE response");}
}
