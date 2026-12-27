package com.ssafy.scope.matching;
import java.util.*;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
@Component
public class RecommendResponseValidator {
    public record Validated(JsonNode envelope,String failureCode) {}
    private final JsonMapper json;
    private static final Set<String> ERRORS=Set.of("INVALID_REQUEST","INTERNAL_AUTH_REQUIRED","MODEL_NOT_CONFIGURED","MODEL_TIMEOUT","MODEL_UNAVAILABLE","OUTPUT_INVALID","UNSUPPORTED_VERSION");
    public RecommendResponseValidator(JsonMapper json){this.json=json;}
    public Validated validate(byte[] bytes,JsonNode request){
        var r=json.readTree(bytes);fields(r,"schema_version","request_id","task","context_echo","status","result","used_source_ids","warnings","error");
        equal(r.get("schema_version"),request.get("schema_version"));equal(r.get("request_id"),request.get("request_id"));literal(r.get("task"),Set.of("RECOMMEND"));equal(r.get("context_echo"),request.get("context"));
        var allowed=new HashSet<String>();request.path("sources").forEach(s->allowed.add(s.path("source_id").asText()));
        var used=ids(r.get("used_source_ids"));require(allowed.containsAll(used));strings(r.get("warnings"));
        String status=text(r.get("status"),1,20);
        if(status.equals("ERROR")){
            require(r.get("result").isNull());var error=r.get("error");fields(error,"code","message","retryable");String code=literal(error.get("code"),ERRORS);text(error.get("message"),0,Integer.MAX_VALUE);require(error.get("retryable").isBoolean());return new Validated(r,code);
        }
        require(status.equals("OK")&&r.get("error").isNull());var result=r.get("result");fields(result,"outcome","candidates");String outcome=literal(result.get("outcome"),Set.of("CANDIDATES","NO_CANDIDATES"));array(result.get("candidates"));require(result.get("candidates").size()<=5);require(outcome.equals("NO_CANDIDATES")==result.get("candidates").isEmpty());
        var candidates=new HashMap<String,JsonNode>();request.path("payload").path("candidates").forEach(c->candidates.put(c.path("member_id").asText(),c));
        var items=new HashSet<String>();request.path("payload").path("posting").path("items").forEach(i->{if(!i.path("state").asText().equals("EXCLUDED"))items.add(i.path("item_id").asText());});
        var postingSources=new HashSet<String>();request.path("sources").forEach(s->{if(s.path("kind").asText().equals("POSTING"))postingSources.add(s.path("source_id").asText());});var seen=new HashSet<String>();
        for(var candidate:result.get("candidates")){
            fields(candidate,"member_id","matched_item_ids","unverified_item_ids","reasons","source_ids");String member=text(candidate.get("member_id"),1,120);require(seen.add(member)&&candidates.containsKey(member));var matched=ids(candidate.get("matched_item_ids"));var unverified=ids(candidate.get("unverified_item_ids"));require(items.containsAll(matched)&&items.containsAll(unverified)&&Collections.disjoint(matched,unverified));strings(candidate.get("reasons"));var cited=ids(candidate.get("source_ids"));require(used.containsAll(cited));
            var permitted=new HashSet<>(postingSources);permitted.add("profile-"+member);candidates.get(member).path("experiences").forEach(e->permitted.add(e.path("source_id").asText()));require(permitted.containsAll(cited));
        }
        return new Validated(r,null);
    }
    private void fields(JsonNode value,String... names){require(value!=null&&value.isObject());Set<String> actual=new HashSet<>();value.properties().forEach(e->actual.add(e.getKey()));require(actual.equals(Set.of(names)));}
    private Set<String> ids(JsonNode value){array(value);var result=new HashSet<String>();for(var x:value)require(result.add(text(x,1,120)));return result;}
    private void strings(JsonNode value){array(value);for(var x:value)text(x,0,Integer.MAX_VALUE);}
    private void array(JsonNode value){require(value!=null&&value.isArray());}
    private String literal(JsonNode value,Set<String> allowed){String t=text(value,1,120);require(allowed.contains(t));return t;}
    private String text(JsonNode value,int min,int max){require(value!=null&&value.isString());String text=value.asText();int length=text.codePointCount(0,text.length());require(length>=min&&length<=max);return text;}
    private void equal(JsonNode a,JsonNode b){require(a!=null&&a.equals(b));}
    private void require(boolean allowed){if(!allowed)throw new IllegalArgumentException("Invalid RECOMMEND response");}
}
