package com.ssafy.scope.agreement;

import java.time.LocalDate;
import com.ssafy.scope.draft.DraftHash;
import tools.jackson.databind.node.ObjectNode;
import java.util.*;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Transport/authority checks; legal applicability and correctness are NOT certified. */
final class ContractIntelligenceResponseValidator {
    private static final List<String> FACTS=List.of("baseAmountWon","baseDurationDays","amountWon","durationDays","items","savedTerms","schedule","criteria","payments");
    private static final List<String> UNRESOLVED=List.of("schedule","acceptanceCriteria","paymentTerms","additionalCosts","cancellationClause","defectSupportClause","paymentClause","sourceCodeClause");
    private static final Map<String,List<String>> TOPICS=Map.ofEntries(
            Map.entry("SCOPE",List.of("items")), Map.entry("PAYMENT",List.of("amountWon","payments","savedTerms")),
            Map.entry("SCHEDULE",List.of("durationDays","schedule")), Map.entry("ACCEPTANCE",List.of("items","criteria","schedule")),
            Map.entry("CHANGE",List.of("items","savedTerms")), Map.entry("DEFECT",List.of("savedTerms")),
            Map.entry("IP",List.of("savedTerms","items")), Map.entry("PRIVACY",List.of("items","savedTerms")),
            Map.entry("CONFIDENTIALITY",List.of("items","savedTerms")), Map.entry("TERMINATION",List.of("savedTerms")),
            Map.entry("DAMAGES",List.of("savedTerms")), Map.entry("DISPUTE",List.of("savedTerms")));
    record Clause(String source,String topic,String citation,String locator,Set<String> checks) {}
    static final Map<String,Clause> CLAUSES=Map.ofEntries(
        Map.entry("PRIVACY",new Clause("matched","PRIVACY","011357:29","A0029.00",Set.of("DATA_ACCESS","DATA_DISPOSAL"))),
        Map.entry("CONFIDENTIALITY",new Clause("matched","CONFIDENTIALITY",null,null,Set.of("SECRET_RANGE","SECRET_RETURN"))),
        Map.entry("DAMAGES",new Clause("matched","DAMAGES","001706:390","A0390.00",Set.of("LOSS_SCOPE","LOSS_PROOF"))),
        Map.entry("DISPUTE",new Clause("matched","DISPUTE","001700:29","A0029.00/P0001",Set.of("COURT_RECORD","COURT_SCOPE","DISPUTE_PROCESS"))),
        Map.entry("WORK_SCOPE",new Clause("items","SCOPE",null,null,Set.of("SCOPE_PENDING","SCOPE_BOUNDARY","SCOPE_OUTPUT"))),
        Map.entry("WORK_DATES",new Clause("schedule","SCHEDULE",null,null,Set.of("CONFIRM_START","DELAY_NOTICE"))),
        Map.entry("AMENDMENT",new Clause("additionalCosts","CHANGE",null,null,Set.of("EXTRA_COST","CHANGE_RECORD"))),
        Map.entry("EXIT_TERMS",new Clause("cancellationClause","TERMINATION",null,null,Set.of("EXIT_HANDOVER","EXIT_SETTLEMENT"))),
        Map.entry("IP_TRANSFER",new Clause("sourceCodeClause","IP","000798:45","A0045.00/P0001",Set.of("TRANSFER_INTENT","TRANSFER_EXTENT"))),
        Map.entry("IP_LICENSE",new Clause("sourceCodeClause","IP","000798:46","A0046.00/P0001",Set.of("LICENSE_INTENT","LICENSE_EXTENT"))),
        Map.entry("DEFECT",new Clause("defectSupportClause","DEFECT","001706:667","A0667.00/P0001",Set.of("FIX_SCOPE","FIX_PROCESS"))),
        Map.entry("ACCEPTANCE",new Clause("criteria","ACCEPTANCE",null,null,Set.of("CHECK_METHOD","CHECK_RESULT"))));
    private static final Map<String,List<String>> SIGNALS=Map.ofEntries(
        Map.entry("PRIVACY",List.of("개인정보","개인 정보","개인식별","연락처","전화번호","이메일","회원정보")),
        Map.entry("CONFIDENTIALITY",List.of("기밀","영업비밀","비밀","비공개","외부 공개","외부 유출","NDA")),
        Map.entry("DAMAGES",List.of("손해배상","손해 배상","배상책임","배상 책임","위약금","손해를 배상")),
        Map.entry("DISPUTE",List.of("분쟁","관할법원","관할 법원","합의관할","중재","소송")));
    private record Pin(String name,String mst,String date,String locator,String kind,String label,String sha) {}
    // Reviewed exports have the same verified source versions and fragment hashes.
    private static final Map<String,String> REVIEWED_SNAPSHOTS=Map.of(
        "2026-12-21","4057fae47e7a4103bad6c78f79588c403856970c4cfc6d029939e8ead2a237e4",
        "2026-12-22","46dd655e36d6a7d7290077fe81486fb90790a9b3339267032801f976b94cae46",
        "2026-12-23","e7b33c0665f081e40cb07ff9ede8e5804ee9148add01cd1f233854a68ebb20fa");
    private static final Map<String,Pin> PINS=Map.ofEntries(
        Map.entry("PRIVACY",new Pin("개인정보 보호법","283839","2026-09-11","A0029.00","ARTICLE","29","7a741feebbd6d535622ed591030acf0986e5ae230b777e1f3339de30d2daa8d7")),
        Map.entry("DAMAGES",new Pin("민법","284415","2026-03-17","A0390.00","ARTICLE","390","c1cc12bcb0c7b30d1d9699db3f1775e242d489c5b178e94d93cc5c9d1e608f47")),
        Map.entry("DISPUTE",new Pin("민사소송법","290113","2026-10-02","A0029.00/P0001","PARAGRAPH","①","bc881d7b5bbdbda1d038beb1fc2c2b332d0b0c853469d623cdd386629bea0a43")),
        Map.entry("DISPUTE2",new Pin("민사소송법","290113","2026-10-02","A0029.00/P0002","PARAGRAPH","②","220e20711934de61149a6f324e2715c028805ff1839d0079a279ead2582910b7")),
        Map.entry("IP_TRANSFER",new Pin("저작권법","285693","2026-10-29","A0045.00/P0001","PARAGRAPH","①","f52487830fd0c436b97903a97eb68dd08c5f1bb56b122467df837a5c79dc8492")),
        Map.entry("IP_LICENSE",new Pin("저작권법","285693","2026-10-29","A0046.00/P0001","PARAGRAPH","①","eea4c178026482145349b7ab007dc41b3b47d33472751137c6638155e871c0ac")),
        Map.entry("DEFECT",new Pin("민법","284415","2026-03-17","A0667.00/P0001","PARAGRAPH","①","7233a2178aa51288637a806570ea381ddc8abe0b5a0abedc9efa5497d5cf68f3")));
    private final JsonMapper json;
    private final String dailyFile;
    ContractIntelligenceResponseValidator(JsonMapper json){this(json,"");}
    ContractIntelligenceResponseValidator(JsonMapper json,String dailyFile){this.json=json;this.dailyFile=dailyFile;}

    // The file belongs to the local operator. Never take the expected pin or
    // the source plan from the HTTP response supplied by the AI service.
    String dailyPin(String day) {
        try {
            var file=java.nio.file.Path.of(dailyFile);
            require(file.isAbsolute() && java.nio.file.Files.size(file)<32768);
            var active=json.readTree(java.nio.file.Files.readAllBytes(file));
            literal(active.get("status"),"VERIFIED");
            literal(active.get("asOfKst"),day);
            var proof=active.get("proof");
            String anchor="2026-12-23";
            require(LocalDate.parse(day).compareTo(LocalDate.parse(anchor))>=0);
            require(derivePin(proof,anchor).equals(REVIEWED_SNAPSHOTS.get(anchor)));
            String pin=derivePin(proof,day);
            literal(active.get("snapshot"),pin);
            return pin;
        } catch(java.io.IOException | RuntimeException failure) {
            throw ContractIntelligenceHttpClient.unavailable();
        }
    }

    private String derivePin(JsonNode proof,String day) {
        var hashes=new DraftHash(json);
        ObjectNode plan=(ObjectNode)proof.get("plan").deepCopy();
        plan.put("as_of_kst",day);
        return hashes.canonical(Map.of("as_of_kst",day,"current",proof.get("current"),
                "plan_sha256",hashes.canonical(plan)));
    }

    JsonNode validate(byte[] response, JsonNode request, String requestSha, String snapshot) {
        if(!dailyFile.isEmpty()) snapshot=dailyPin(request.path("asOfKst").asText());
        try {
            var r=json.readTree(response);
            var hashes=new DraftHash(json);
            String operation=request.path("operation").asText();
            boolean payment=Set.of("PAYMENT_START","PAYMENT_POLL").contains(operation);
            String task=operation.replaceFirst("_(START|POLL)$","");
            boolean clause=!task.equals(operation)&&CLAUSES.containsKey(task);
            require(payment || clause || "PREVIEW_ONLY".equals(operation));
            if(payment) fields(r,"schemaVersion","requestId","task","requestSha256","status","modelCalled","allowCommit","preview","legalEvidence","paymentReview");
            else if(clause) fields(r,"schemaVersion","requestId","task","requestSha256","status","modelCalled","allowCommit","preview","legalEvidence","clauseReview");
            else fields(r,"schemaVersion","requestId","task","requestSha256","status","modelCalled","allowCommit","preview","legalEvidence");
            for (String key:List.of("schemaVersion","requestId","task")) equal(r.get(key),request.get(key));
            literal(r.get("requestSha256"),requestSha);
            literal(r.get("status"),payment?"PAYMENT_REVIEW_ONLY":clause?"CLAUSE_REVIEW_ONLY":"PREVIEW_ONLY_MODEL_NOT_CONFIGURED");
            if(!payment&&!clause) no(r.get("modelCalled"));
            no(r.get("allowCommit"));
            var b=request.get("basis"); var p=r.get("preview");
            fields(p,"schemaVersion","status","guard","basisDigest","facts","unresolved","proposalContext","agreementState","legalReviewStatus","externalTransfer");
            literal(p.get("schemaVersion"),"contract-intelligence-preview-v1");
            literal(p.get("status"),"DRAFT_ONLY_REQUIRES_USER_REVIEW");
            literal(p.get("legalReviewStatus"),"NOT_EXECUTED");literal(p.get("externalTransfer"),"PROHIBITED");
            for(String key:List.of("guard","proposalContext","agreementState")) equal(p.get(key),b.get(key));
            literal(p.get("basisDigest"),hashes.canonical(b));
            var f=p.get("facts"); fields(f,FACTS.toArray(String[]::new));
            for(String key:FACTS) equal(f.get(key),b.get(key));
            var unresolved=new ArrayList<String>();
            for(var i:b.get("items")) if("DEFERRED".equals(i.path("scopeType").asText())) unresolved.add("requirement:"+i.path("requirementId").asText());
            if("DRAFT_TERMS_INCOMPLETE".equals(b.path("agreementState").asText())) unresolved.addAll(UNRESOLVED);
            equal(p.get("unresolved"),json.valueToTree(unresolved));

            var e=r.get("legalEvidence");
            fields(e,"schemaVersion","status","guard","basisDigest","snapshotSha256","asOfKst","topics","externalTransfer","legalDecision");
            literal(e.get("schemaVersion"),"contract-intelligence-legal-evidence-v1");literal(e.get("status"),"TOPIC_CANDIDATES_ONLY");
            literal(e.get("externalTransfer"),"PROHIBITED");literal(e.get("legalDecision"),"NOT_EXECUTED");
            equal(e.get("guard"),b.get("guard"));equal(e.get("basisDigest"),p.get("basisDigest"));
            literal(e.get("snapshotSha256"),snapshot);equal(e.get("asOfKst"),request.get("asOfKst"));
            LocalDate asOf=LocalDate.parse(e.get("asOfKst").asText());
            if(dailyFile.isEmpty() || REVIEWED_SNAPSHOTS.containsKey(asOf.toString()))
                require(snapshot.equals(REVIEWED_SNAPSHOTS.get(asOf.toString())));
            var topics=e.get("topics"); require(topics.isArray()&&topics.size()==TOPICS.size());
            var seen=new HashSet<String>();
            for(var t:topics){
                fields(t,"topic","sourceFields","retrievalStatus","candidates","applicability");
                String topic=t.get("topic").asText();require(TOPICS.containsKey(topic)&&seen.add(topic));
                equal(t.get("sourceFields"),json.valueToTree(TOPICS.get(topic)));literal(t.get("applicability"),"UNVERIFIED");
                var candidates=t.get("candidates");require(candidates.isArray()&&candidates.size()<=5);
                literal(t.get("retrievalStatus"),candidates.size()==0?"NEEDS_REVIEW":"CANDIDATES_REQUIRE_REVIEW");
                var ids=new HashSet<String>();
                for(var c:candidates){
                    fields(c,"citation_id","law_id","law_name","mst","effective_on","article_no","article_branch","article_effective_on","title","source_url","raw_sha256","version_content_sha256","fragments","retrieval_score","applicability");
                    literal(c.get("applicability"),"UNVERIFIED");hex(c.get("raw_sha256"));hex(c.get("version_content_sha256"));
                    require(c.get("citation_id").isString()&&ids.add(c.get("citation_id").asText()));
                    require(!LocalDate.parse(c.get("effective_on").asText()).isAfter(asOf));
                    if(!c.get("article_effective_on").isNull()) require(!LocalDate.parse(c.get("article_effective_on").asText()).isAfter(asOf));
                    require(c.get("law_id").isString()&&c.get("law_id").asText().matches("[0-9]{6}")
                            &&c.get("mst").isString()&&c.get("mst").asText().matches("[0-9]+"));
                    // Source URL is a sanitized, exact official reference, never a credential or arbitrary link.
                    literal(c.get("source_url"),"https://www.law.go.kr/DRF/lawService.do?target=eflaw&type=XML&MST="
                            +c.get("mst").asText()+"&efYd="+c.get("effective_on").asText().replace("-",""));
                    var fragments=c.get("fragments");require(fragments.isArray()&&fragments.size()>0);
                    var locators=new HashSet<String>();
                    for(var fragment:fragments){
                        fields(fragment,"locator","parent_locator","node_kind","article_no","article_branch","article_effective_on","ordinal_in_parent","official_label","article_title","original_text","fragment_sha256");
                        require(fragment.get("locator").isString()&&locators.add(fragment.get("locator").asText())&&fragment.get("original_text").isString());
                        var original=((ObjectNode)fragment).deepCopy();
                        original.remove("fragment_sha256");
                        literal(fragment.get("fragment_sha256"),hashes.canonical(original));
                        equal(fragment.get("article_no"),c.get("article_no"));equal(fragment.get("article_branch"),c.get("article_branch"));hex(fragment.get("fragment_sha256"));
                    }
                }
            }
            if(payment) validatePayment(r,b,p,e);
            if(clause) validateClause(r,b,p,e,task);
            return r;
        } catch(RuntimeException ex){throw ContractIntelligenceHttpClient.invalid();}
    }
    private static List<String> matchingText(JsonNode basis,String task){
        var words=SIGNALS.get(task);
        if(words==null) return List.of();
        var rows=new ArrayList<String>();
        for(var value:basis.path("savedTerms").properties()) rows.add(value.getValue().asText());
        for(var item:basis.path("items")) if("INCLUDED".equals(item.path("scopeType").asText()))
            rows.add(item.path("title").asText()+"\n"+item.path("text").asText());
        return rows.stream().filter(row->words.stream().anyMatch(row::contains)).toList();
    }
    private static final Set<String> CITABLE_CHECKS=Set.of(
            "DATA_ACCESS","LOSS_SCOPE","COURT_RECORD","COURT_SCOPE",
            "TRANSFER_INTENT","TRANSFER_EXTENT","LICENSE_INTENT","LICENSE_EXTENT","FIX_SCOPE");
    private static boolean referenceAllowed(String task,List<String> rows){
        var cues=switch(task){
            case "PRIVACY" -> List.of("보호조치","보호 조치","접근","안전조치","접속기록");
            case "DAMAGES" -> List.of("불이행","이행하지");
            case "DISPUTE" -> List.of("관할법원","관할 법원","합의관할");
            default -> List.<String>of();
        };
        return rows.stream().anyMatch(row->cues.stream().anyMatch(row::contains));
    }
    private static void validateClause(JsonNode r,JsonNode basis,JsonNode preview,JsonNode evidence,String task){
        var rule=CLAUSES.get(task);
        var review=r.get("clauseReview");
        fields(review,"topic","basisDigest","snapshotSha256","legalValidity","allowCommit","status","check","citations");
        literal(review.get("topic"),task);
        equal(review.get("basisDigest"),preview.get("basisDigest"));
        equal(review.get("snapshotSha256"),evidence.get("snapshotSha256"));
        literal(review.get("legalValidity"),"NOT_DETERMINED");
        no(review.get("allowCommit"));
        if(!task.equals("WORK_SCOPE")) literal(basis.get("agreementState"),"SAVED_DRAFT_TERMS");
        else require(Set.of("DRAFT_TERMS_INCOMPLETE","SAVED_DRAFT_TERMS").contains(basis.path("agreementState").asText()));
        var source=basis.path("savedTerms").path(rule.source());
        var matched=matchingText(basis,task);
        switch(rule.source()){
            case "matched" -> {
                if(matched.isEmpty()||matched.stream().anyMatch(x->x.contains("<|"))) literal(review.get("status"),"NO_MATCH");
            }
            case "items","criteria" -> require(basis.path(rule.source()).isArray()&&!basis.path(rule.source()).isEmpty());
            case "schedule" -> require(Set.of("AGREED_START","FIXED_DATE").contains(basis.at("/schedule/startMode").asText()));
            default -> require(source.isString()&&!source.asText().isBlank());
        }
        String state=review.get("status").asText();
        require(r.get("modelCalled").isBoolean() && r.get("modelCalled").asBoolean()==!Set.of("RUNNING","NO_MATCH").contains(state));
        var refs=review.get("citations");
        require(refs.isArray());
        if(Set.of("RUNNING","HELD","NO_MATCH").contains(state)){
            require(review.get("check").isNull() && refs.isEmpty());
            return;
        }
        String code=review.get("check").asText();
        require(review.get("check").isString()&&rule.checks().contains(code));
        if(task.equals("WORK_SCOPE")){
            String scope=switch(code){
                case "SCOPE_PENDING" -> "DEFERRED";
                case "SCOPE_BOUNDARY" -> "EXCLUDED";
                default -> "INCLUDED";
            };
            boolean present=false;
            for(var row:basis.path("items")){
                String current=row.path("scopeType").asText();
                if("DEFERRED".equals(current)) require(code.equals("SCOPE_PENDING"));
                if(scope.equals(current)) present=true;
            }
            require(present);
        }
        if(code.equals("CONFIRM_START")) literal(basis.at("/schedule/startMode"),"AGREED_START");
        if(code.equals("TRANSFER_EXTENT")) require(source.asText().contains("양도")||source.asText().contains("이전"));
        if(code.equals("LICENSE_EXTENT")) require(
            List.of("허락","허용","라이선스","사용권","이용권").stream().anyMatch(source.asText()::contains)
            || java.util.regex.Pattern.compile("(?:의뢰인|발주자|발주사|고객사|구매자|갑)(?:은|는|이|가)\\s*[^.?!\\n]{0,100}?(?:이용|사용)\\s*할\\s*수\\s*있(?:다|습니다|음)(?=[.\\s,]|$)").matcher(source.asText()).find());
        boolean cite=rule.citation()!=null && (!SIGNALS.containsKey(task)||referenceAllowed(task,matched));
        if(task.equals("DISPUTE")) require(code.equals("DISPUTE_PROCESS")!=cite);
        if(task.equals("PRIVACY") && !cite && matched.stream().anyMatch(row->
                List.of("보관","보유","삭제","파기","폐기").stream().anyMatch(row::contains)))
            require(code.equals("DATA_DISPOSAL"));
        if(!cite || !CITABLE_CHECKS.contains(code)){
            require("FACT_ONLY".equals(state)&&refs.isEmpty());
            return;
        }
        require("REVIEW_REQUIRED".equals(state)&&refs.size()==(task.equals("DISPUTE")?2:1));
        validateReference(rule,evidence,refs.get(0),PINS.get(task));
        if(task.equals("DISPUTE")) validateReference(rule,evidence,refs.get(1),PINS.get("DISPUTE2"));
    }
    private static void validateReference(Clause rule, JsonNode evidence, JsonNode ref, Pin pin){
        fields(ref,"citationId","locator","fragmentSha256");
        literal(ref.get("citationId"),rule.citation());
        literal(ref.get("locator"),pin.locator());
        literal(ref.get("fragmentSha256"),pin.sha());
        for(var t:evidence.get("topics")) if(t.path("topic").asText().equals(rule.topic()))
            for(var c:t.get("candidates")) if(c.path("citation_id").asText().equals(rule.citation()))
                for(var f:c.get("fragments")) if(f.path("locator").asText().equals(pin.locator())){
                    literal(f.get("official_label"),pin.label());
                    literal(f.get("node_kind"),pin.kind());
                    literal(f.get("fragment_sha256"),pin.sha());
                    literal(c.get("law_name"),pin.name());
                    literal(c.get("mst"),pin.mst());
                    literal(c.get("effective_on"),pin.date());
                    require(rule.citation().equals(c.path("law_id").asText()+":"+c.path("article_no").asInt())
                            &&c.path("article_branch").asInt()==0);
                    return;
                }
        throw new IllegalArgumentException("Missing clause evidence");
    }
    private static void validatePayment(JsonNode r, JsonNode basis, JsonNode preview, JsonNode evidence){
        var review=r.get("paymentReview");
        fields(review,"topic","basisDigest","snapshotSha256","legalValidity","allowCommit","timing","status","question","applicationCheck","citations");
        literal(review.get("topic"),"PAYMENT");
        equal(review.get("basisDigest"),preview.get("basisDigest"));
        equal(review.get("snapshotSha256"),evidence.get("snapshotSha256"));
        literal(review.get("legalValidity"),"NOT_DETERMINED"); no(review.get("allowCommit"));
        var payments=basis.path("payments");
        require(payments.isArray() && payments.size()==1);
        var pay=payments.get(0);
        equal(pay.get("conditionText"),basis.path("savedTerms").get("paymentClause"));
        equal(pay.get("amountWon"),basis.get("amountWon"));
        var timing=review.get("timing");
        fields(timing,"state","dueDate","mentionsApproval","timingCue");
        equal(timing.get("dueDate"),pay.get("dueDate"));
        var cue=timing.get("timingCue");
        String clause=pay.get("conditionText").asText();
        require(cue.isNull() || (cue.isString()&&!cue.asText().isBlank()&&clause.contains(cue.asText())));
        literal(timing.get("state"),!pay.get("dueDate").isNull()?"DATED":cue.isNull()?"NO_DATE_OR_RECOGNIZED_TIMING":"TEXT_TIMING_REQUIRES_REVIEW");
        require(timing.get("mentionsApproval").isBoolean() && timing.get("mentionsApproval").asBoolean()==
                java.util.regex.Pattern.compile("결재|내부\\s*승인|지급\\s*승인|회계\\s*승인",java.util.regex.Pattern.UNICODE_CHARACTER_CLASS).matcher(clause).find());
        String state=review.get("status").asText();
        require(Set.of("RUNNING","HELD","REVIEW_REQUIRED").contains(state));
        require(r.get("modelCalled").isBoolean() && r.get("modelCalled").asBoolean()==!state.equals("RUNNING"));
        var refs=review.get("citations");require(refs.isArray());
        if(!state.equals("REVIEW_REQUIRED")){
            require(refs.isEmpty()&&review.get("question").isNull()&&review.get("applicationCheck").isNull());
            return;
        }
        for(String field:List.of("question","applicationCheck")){
            var q=review.get(field);
            require(q.isString()&&q.asText().length()<=250&&q.asText().strip().matches(".+[?？]"));
        }
        require(!refs.isEmpty());
        var seen=new HashSet<String>();
        for(var ref:refs){
            fields(ref,"citationId","locator","fragmentSha256"); hex(ref.get("fragmentSha256"));
            boolean found=false;
            for(var t:evidence.get("topics")) if("PAYMENT".equals(t.path("topic").asText()))
                for(var c:t.get("candidates")) if(c.get("citation_id").equals(ref.get("citationId")))
                    for(var f:c.get("fragments")) if(f.get("locator").equals(ref.get("locator"))
                            && f.get("fragment_sha256").equals(ref.get("fragmentSha256"))) found=true;
            require(found&&seen.add(ref.get("citationId").asText()+"/"+ref.get("locator").asText()));
        }
    }
    private static void require(boolean condition){if(!condition)throw new IllegalArgumentException("Invalid contract-intelligence response");}
    private static void fields(JsonNode n,String... names){require(n!=null&&n.isObject()&&n.size()==names.length);for(String name:names)require(n.has(name));}
    private static void equal(JsonNode a,JsonNode b){require(a!=null&&a.equals(b));}
    private static void literal(JsonNode n,String v){require(n!=null&&n.isString()&&v.equals(n.asText()));}
    private static void hex(JsonNode n){require(n!=null&&n.isString()&&n.asText().matches("[a-f0-9]{64}"));}
    private static void no(JsonNode n){require(n!=null&&n.isBoolean()&&!n.asBoolean());}
}
