package com.ssafy.scope.agreement;
import java.util.*;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
@Component
public class ReviewGuideValidator {
    public record Validated(JsonNode envelope,String failureCode) {}
    private final JsonMapper json;
    private static final Set<String> ERRORS=Set.of("INVALID_REQUEST","INTERNAL_AUTH_REQUIRED","MODEL_NOT_CONFIGURED","MODEL_TIMEOUT","MODEL_UNAVAILABLE","OUTPUT_INVALID","UNSUPPORTED_VERSION");
    public ReviewGuideValidator(JsonMapper json){this.json=json;}
    public Validated validate(byte[] bytes,JsonNode request){
        var r=json.readTree(bytes);fields(r,"schema_version","request_id","task","context_echo","status","result","used_source_ids","warnings","error");
        equal(r.get("schema_version"),request.get("schema_version"));equal(r.get("request_id"),request.get("request_id"));literal(r.get("task"),Set.of("REVIEW_GUIDE"));equal(r.get("context_echo"),request.get("context"));
        var allowed=new HashSet<String>();request.path("sources").forEach(s->allowed.add(s.path("source_id").asText()));
        var used=ids(r.get("used_source_ids"));require(allowed.containsAll(used));strings(r.get("warnings"));
        String status=text(r.get("status"),1,20);
        if(status.equals("ERROR")){
            require(r.get("result").isNull());var error=r.get("error");fields(error,"code","message","retryable");String code=literal(error.get("code"),ERRORS);text(error.get("message"),0,Integer.MAX_VALUE);require(error.get("retryable").isBoolean());return new Validated(r,code);
        }
        require(status.equals("OK")&&r.get("error").isNull());var result=r.get("result");fields(result,"guide_items","missing_environment","execution_status","overall_acceptance");literal(result.get("execution_status"),Set.of("NOT_EXECUTED"));literal(result.get("overall_acceptance"),Set.of("NOT_DECIDED"));strings(result.get("missing_environment"));var criteria=new HashMap<String,JsonNode>();request.path("payload").path("agreement").path("criteria").forEach(c->criteria.put(c.path("criterion_id").asText(),c));array(result.get("guide_items"));var cited=new HashSet<String>();var seen=new HashSet<String>();for(var g:result.get("guide_items")){fields(g,"criterion_id","requirement_id","steps","expected_result","source_ids");String id=text(g.get("criterion_id"),1,120);require(seen.add(id)&&criteria.containsKey(id));var c=criteria.get(id);equal(g.get("requirement_id"),c.get("requirement_id"));equal(g.get("expected_result"),c.get("expected_result"));array(g.get("steps"));require(g.get("steps").size()>=1&&g.get("steps").size()<=12);for(var step:g.get("steps"))text(step,1,2000);var refs=ids(g.get("source_ids"));
            var basis=ids(c.get("source_ids"));
            require(!basis.isEmpty() && used.containsAll(refs) && refs.containsAll(basis));
            require(guideEvidence(request,c).containsAll(refs));
            cited.addAll(refs);
        }
        require(seen.equals(criteria.keySet()) && used.equals(cited));
        return new Validated(r,null);
    }
    // Only this criterion, its requirement and current, explicitly linked correction evidence.
    Set<String> guideEvidence(JsonNode request, JsonNode criterion) {
        var refs=new HashSet<>(ids(criterion.path("source_ids")));
        // Optional method evidence must be a sibling of this exact criterion.
        for(var source:request.path("sources")) {
            String id=source.path("source_id").asText();
            if(id.endsWith("-method") && refs.contains(id.substring(0,id.length()-7)))refs.add(id);
        }
        var payload=request.path("payload");
        for(var item:payload.path("agreement").path("items"))
            if(item.path("item_id").equals(criterion.path("requirement_id")))
                item.path("source_ids").forEach(id -> refs.add(id.asText()));
        var delivery=payload.path("delivery");
        String prefix="delivery-"+delivery.path("delivery_id").asText().replaceFirst("^delivery-","")+"-correction-";
        for(var correction:delivery.path("corrections")) {
            if(!correction.path("criterion_id").equals(criterion.path("criterion_id")))continue;
            for(var id:correction.path("evidence_source_ids"))
                if(id.asText().startsWith(prefix) && id.asText().endsWith("-verification"))refs.add(id.asText());
        }
        for(var source:request.path("sources"))
            if("HISTORICAL_REFERENCE".equals(source.path("role").asText()))
                refs.remove(source.path("source_id").asText());
        return refs;
    }
    private void fields(JsonNode value,String... names){require(value!=null&&value.isObject());Set<String> actual=new HashSet<>();value.properties().forEach(e->actual.add(e.getKey()));require(actual.equals(Set.of(names)));}
    private Set<String> ids(JsonNode value){array(value);var result=new HashSet<String>();for(var x:value)require(result.add(text(x,1,120)));return result;}
    private void strings(JsonNode value){array(value);for(var x:value)text(x,0,Integer.MAX_VALUE);}
    private void array(JsonNode value){require(value!=null&&value.isArray());}
    private String literal(JsonNode value,Set<String> allowed){String t=text(value,1,120);require(allowed.contains(t));return t;}
    private String text(JsonNode value,int min,int max){require(value!=null&&value.isString());String text=value.asText();int length=text.codePointCount(0,text.length());require(length>=min&&length<=max);return text;}
    private void equal(JsonNode a,JsonNode b){require(a!=null&&a.equals(b));}
    private void require(boolean allowed){if(!allowed)throw new IllegalArgumentException("Invalid REVIEW_GUIDE response");}
}
