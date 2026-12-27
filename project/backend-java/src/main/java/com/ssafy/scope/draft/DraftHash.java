package com.ssafy.scope.draft;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
public class DraftHash {
    private final JsonMapper json;
    public DraftHash(JsonMapper json){this.json=json;}
    public String scope(long id,long version,String title,DraftDtos.Content content){
        // Empty answers preserve the exact pre-03C hash for existing drafts and saved AI requests.
        var c=new LinkedHashMap<String,Object>(json.convertValue(content,Map.class));
        c.remove("appliedSources");
        if(content.consultationAnswers().isEmpty())c.remove("consultationAnswers");
        return sha(json.writeValueAsString(sort(Map.of("draftId",Long.toString(id),"draftVersion",version,"title",title,"content",c))));
    }
    public String canonical(Object value){return sha(canonicalJson(value));}
    /** Stable JSON for generated metadata embedded as source text, including nested maps. */
    public String canonicalJson(Object value){return json.writeValueAsString(sort(json.convertValue(value,Object.class)));}
    public String sha(String text){return shaBytes(text.getBytes(StandardCharsets.UTF_8));}
    public String shaBytes(byte[] bytes){
        try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));}
        catch(Exception e){throw new IllegalStateException(e);}
    }
    private Object sort(Object value){
        if(value instanceof Map<?,?> map){var sorted=new TreeMap<String,Object>();map.forEach((k,v)->sorted.put((String)k,sort(v)));return sorted;}
        if(value instanceof List<?> list)return list.stream().map(this::sort).toList();
        return value;
    }
}
