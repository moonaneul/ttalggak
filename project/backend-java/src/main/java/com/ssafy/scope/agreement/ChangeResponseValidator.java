package com.ssafy.scope.agreement;
import java.util.*;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
@Component
public class ChangeResponseValidator {
    public record Validated(JsonNode envelope,String failureCode) {}
    private final JsonMapper json;
    private static final Set<String> ERRORS=Set.of("INVALID_REQUEST","INTERNAL_AUTH_REQUIRED","MODEL_NOT_CONFIGURED","MODEL_TIMEOUT","MODEL_UNAVAILABLE","OUTPUT_INVALID","UNSUPPORTED_VERSION");
    public ChangeResponseValidator(JsonMapper json){this.json=json;}
    public Validated validate(byte[] bytes,JsonNode request){
        var r=json.readTree(bytes);fields(r,"schema_version","request_id","task","context_echo","status","result","used_source_ids","warnings","error");
        equal(r.get("schema_version"),request.get("schema_version"));equal(r.get("request_id"),request.get("request_id"));literal(r.get("task"),Set.of("CHANGE"));equal(r.get("context_echo"),request.get("context"));
        var allowed=new HashSet<String>();request.path("sources").forEach(s->allowed.add(s.path("source_id").asText()));
        var used=ids(r.get("used_source_ids"));require(allowed.containsAll(used));strings(r.get("warnings"));
        String status=text(r.get("status"),1,20);
        if(status.equals("ERROR")){
            require(r.get("result").isNull());var error=r.get("error");fields(error,"code","message","retryable");String code=literal(error.get("code"),ERRORS);text(error.get("message"),0,Integer.MAX_VALUE);require(error.get("retryable").isBoolean());return new Validated(r,code);
        }
        require(status.equals("OK") && r.get("error").isNull());
        var result = r.get("result");
        fields(result, "classification_candidate", "related_requirement_ids", "explanation", "questions", "price_delta", "source_ids");
        String classification = literal(result.get("classification_candidate"), Set.of("IN_SCOPE_CORRECTION_CANDIDATE", "CONTRACT_CHANGE_CANDIDATE", "NEEDS_CLARIFICATION"));
        var related = ids(result.get("related_requirement_ids"));
        var agreement = request.path("payload").path("agreement");
        var requirements = new HashSet<String>();
        agreement.path("items").forEach(i -> requirements.add(i.path("item_id").asText()));
        require(requirements.containsAll(related));
        text(result.get("explanation"), 0, Integer.MAX_VALUE);
        strings(result.get("questions"));
        require(result.get("price_delta").isNull());
        var citations = ids(result.get("source_ids"));
        require(used.containsAll(citations));
        if (classification.equals("IN_SCOPE_CORRECTION_CANDIDATE")) {
            requireCorrectionGrounding(request, agreement, related, citations);
        }
        return new Validated(r, null);
    }
    // An in-scope correction needs evidence from an included requirement in the confirmed agreement.
    // This verifies contractual provenance; actual semantic relevance still requires the parties' review.
    private void requireCorrectionGrounding(JsonNode request, JsonNode agreement, Set<String> related, Set<String> citations) {
        require(!related.isEmpty());
        var confirmed = new HashSet<String>();
        for (var source : request.path("sources")) {
            if (source.path("role").asText().equals("CURRENT_CONFIRMED")) {
                confirmed.add(source.path("source_id").asText());
            }
        }
        for (var item : agreement.path("items")) {
            String id = item.path("item_id").asText();
            if (!related.contains(id)) continue;
            require(item.path("state").asText().equals("KNOWN"));
            var linked = new HashSet<String>();
            item.path("source_ids").forEach(source -> linked.add(source.asText()));
            for (var criterion : agreement.path("criteria")) {
                if (criterion.path("requirement_id").asText().equals(id)) {
                    criterion.path("source_ids").forEach(source -> linked.add(source.asText()));
                }
            }
            linked.retainAll(confirmed);
            require(!Collections.disjoint(linked, citations));
        }
    }
    private void fields(JsonNode value,String... names){require(value!=null&&value.isObject());Set<String> actual=new HashSet<>();value.properties().forEach(e->actual.add(e.getKey()));require(actual.equals(Set.of(names)));}
    private Set<String> ids(JsonNode value){array(value);var result=new HashSet<String>();for(var x:value)require(result.add(text(x,1,120)));return result;}
    private void strings(JsonNode value){array(value);for(var x:value)text(x,0,Integer.MAX_VALUE);}
    private void array(JsonNode value){require(value!=null&&value.isArray());}
    private String literal(JsonNode value,Set<String> allowed){String t=text(value,1,120);require(allowed.contains(t));return t;}
    private String text(JsonNode value,int min,int max){require(value!=null&&value.isString());String text=value.asText();int length=text.codePointCount(0,text.length());require(length>=min&&length<=max);return text;}
    private void equal(JsonNode a,JsonNode b){require(a!=null&&a.equals(b));}
    private void require(boolean allowed){if(!allowed)throw new IllegalArgumentException("Invalid CHANGE response");}
}
