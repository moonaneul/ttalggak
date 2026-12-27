package com.ssafy.scope.agreement;

import java.util.List;
import java.util.Map;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import tools.jackson.databind.JsonNode;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT, properties={"spring.profiles.active=db"})
@EnabledIfEnvironmentVariable(named="RUN_FEEDBACK_INTEGRATION", matches="true")
@DirtiesContext
class FeedbackHttpIntegrationTest extends AgreementFlowFixture {
    private Map<String,Object> feedback(String text) {
        return Map.of("confirmProfileSharing",true,"body",text,"tags",List.of("CLEAR","PUNCTUAL"));
    }

    private JsonNode read(Browser viewer, String path) throws Exception {
        var r=viewer.call("GET",path,null,null,false);
        ok(r);
        return data(r);
    }

    private Flow finished() throws Exception {
        var r=ready(false);
        var paid=pay(r,open(r),3210000,null);
        closed(r,settled(r,received(r,paid,"CONFIRM",null)));
        return r.a().flow();
    }

    @Test void bothPartiesMustSubmitAndReportsSurviveReplay() throws Exception {
        var f=finished();
        var owner=f.c().owner();
        var dev=f.c().developer();
        var stranger=member();
        String base=space(f.offer()), path=base+"/feedback";
        String workspace=f.offer().path("workspaceId").asText();
        String eventKey="FEEDBACK_AVAILABLE:"+workspace;
        var snapshot=read(owner,base+"/completion");
        var initial=read(dev,path);
        var first=feedback("안내가 꼼꼼했어요.");
        var second=feedback("요청이 명확했어요.");
        String ownerKey=key(), devKey=key();
        var submitted=owner.call("POST",path,first,ownerKey,true);
        ok(submitted);
        assertEquals("안내가 꼼꼼했어요.",data(submitted).path("mine").path("body").asText());
        assertTrue(data(submitted).path("received").isNull());
        assertEquals(initial,read(dev,path));
        assertTrue(feedbackNotices(owner,eventKey).isEmpty());
        assertTrue(feedbackNotices(dev,eventKey).isEmpty());
        ok(owner.call("POST",path,first,ownerKey,true));
        error(owner.call("POST",path,second,ownerKey,true),409,"IDEMPOTENCY_CONFLICT");
        error(owner.call("POST",path,first,key(),true),409,"STATE_CONFLICT");
        var report=Map.of("reason","PRIVACY","evidenceUrl","https://example.test/review");
        error(dev.call("POST",path+"/report",report,key(),true),404,"RESOURCE_NOT_FOUND");
        error(owner.call("POST",path+"/report",report,key(),true),404,"RESOURCE_NOT_FOUND");
        var both=dev.call("POST",path,second,devKey,true);
        ok(both);
        assertEquals(data(submitted).path("mine"),data(both).path("received"));
        assertEquals(data(both).path("mine"),read(owner,path).path("received"));
        var notices=feedbackNotices(owner,eventKey);
        assertEquals(1,notices.size());
        assertEquals("WORKSPACE",notices.getFirst().path("targetKind").asText());
        assertEquals(workspace,notices.getFirst().path("targetId").asText());
        assertTrue(feedbackNotices(dev,eventKey).isEmpty());
        assertTrue(feedbackNotices(stranger,eventKey).isEmpty());
        String reportKey=key();
        var hidden=dev.call("POST",path+"/report",report,reportKey,true);
        ok(hidden);
        assertTrue(data(hidden).path("reported").asBoolean());
        assertTrue(data(hidden).path("received").isNull());
        ok(dev.call("POST",path+"/report",report,reportKey,true));
        assertEquals(data(hidden),read(dev,path));
        var replay=dev.call("POST",path,second,devKey,true);
        ok(replay);
        assertEquals(data(hidden),data(replay));
        assertEquals(notices,feedbackNotices(owner,eventKey));
        assertFalse(read(owner,path).path("reported").asBoolean());
        assertEquals(snapshot,read(dev,base+"/completion"));
        assertFalse(read(dev,base+"/history").toString().contains("꼼꼼"));
        long feedbackId=jdbc.queryForObject("SELECT id FROM project_feedback WHERE workspace_id=? AND author_id=?",Long.class,
                f.offer().path("workspaceId").asLong(),owner.id);
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM reports WHERE target_kind='REVIEW' AND target_id=? AND reporter_id=?",
                Integer.class,feedbackId,dev.id));
        long operatorId=member().id;
        String login=jdbc.queryForObject("SELECT login_id FROM members WHERE id=?",String.class,operatorId);
        jdbc.update("UPDATE members SET account_type='ADMIN',auth_version=auth_version+1 WHERE id=?",operatorId);
        var operator=new Browser();
        operator.token();
        ok(operator.call("POST","/sessions",Map.of("loginId",login,"password","Synthetic-matching-password!"),null,true));
        operator.token();
        var item=read(operator,"/admin/reports?targetKind=REVIEW").path("items").valueStream()
                .filter(row->row.path("targetId").asLong()==feedbackId).findFirst().orElseThrow();
        assertEquals("https://example.test/review",item.path("evidenceUrl").asText());
        assertEquals("안내가 꼼꼼했어요.",item.path("reviewText").asText());
        assertEquals(Long.toString(owner.id),item.path("restrictionTargetId").asText());
        ok(operator.call("POST","/admin/reports/"+item.path("reportId").asText()+"/resolve",
                Map.of("resolution","GUIDANCE","reason","후기 확인"),key(),true));
        assertFalse(item.has("workspaceId"));
        assertEquals(404,operator.call("GET",base+"/agreement",null,null,false).statusCode());
    }

    private List<JsonNode> feedbackNotices(Browser viewer, String eventKey) throws Exception {
        return read(viewer,"/notifications").path("items").valueStream()
                .filter(item -> eventKey.equals(item.path("eventKey").asText()))
                .toList();
    }

    @Test void rejectsUnfinishedWorkspacesAndInvalidInputs() throws Exception {
        var f=flow();
        var path=space(f.offer())+"/feedback";
        var owner=f.c().owner();
        error(owner.call("GET",path,null,null,false),404,"RESOURCE_NOT_FOUND");
        error(owner.call("POST",path,feedback("아직 협의 중"),key(),true),404,"RESOURCE_NOT_FOUND");
        var done=finished();
        path=space(done.offer())+"/feedback";
        owner=done.c().owner();
        var stranger=member();
        error(stranger.call("GET",path,null,null,false),404,"RESOURCE_NOT_FOUND");
        error(stranger.call("POST",path,feedback("무단 등록"),key(),true),404,"RESOURCE_NOT_FOUND");
        error(stranger.call("POST",path+"/report",Map.of("reason","ABUSE"),key(),true),404,"RESOURCE_NOT_FOUND");
        error(owner.call("POST",path,feedback("후기"),key(),false),403,"CSRF_INVALID");
        error(owner.call("POST",path,feedback("후기"),null,true),400,"VALIDATION_FAILED");
        for (var body:List.of(Map.of("body","미확인","tags",List.of()),
                Map.of("confirmProfileSharing",false,"body","비공개","tags",List.of()),feedback("  "),feedback("가".repeat(301)),feedback("가상 010-0000-0000"),
                feedback("demo@example.invalid"),feedback("https://example.invalid"),
                Map.of("confirmProfileSharing",true,"body","후기","tags",List.of("CLEAR","CLEAR")),
                Map.of("confirmProfileSharing",true,"body","후기","tags",List.of("BAD")),
                Map.of("confirmProfileSharing",true,"body","후기","tags",List.of("CLEAR","RESPONSIVE","PUNCTUAL","THOROUGH")))) {
            error(owner.call("POST",path,body,key(),true),400,"VALIDATION_FAILED");
        }
        error(owner.call("POST",path+"/report",Map.of("reason","INVALID"),key(),true),400,"VALIDATION_FAILED");
        assertTrue(read(owner,path).path("mine").isNull());
    }

    @Test void simultaneousSubmissionsFromSameAccountHaveOneWinner() throws Exception {
        var f=finished();
        var owner=f.c().owner();
        var path=space(f.offer())+"/feedback";
        try(var pool=Executors.newFixedThreadPool(2)) {
            var a=pool.submit(()->owner.call("POST",path,feedback("첫 번째"),key(),true));
            var b=pool.submit(()->owner.call("POST",path,feedback("두 번째"),key(),true));
            assertEquals(List.of(200,409),List.of(a.get().statusCode(),b.get().statusCode()).stream().sorted().toList());
        }
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM project_feedback WHERE workspace_id=?",
                Integer.class,f.offer().path("workspaceId").asLong()));
    }

    @Test void onlyRecipientCanHideTextWithoutChangingAverage() throws Exception {
        var f=finished();
        var dev=f.c().developer();
        var owner=f.c().owner();
        var viewer=member();
        String path=space(f.offer())+"/feedback";
        String profilePath="/developer-profiles/"+dev.id+"/feedback";
        com.ssafy.scope.profile.ProfileFixtures.publish(dev::call,jdbc,profile(1,true));
        var input=new java.util.HashMap<String,Object>();
        input.put("body","일정 준수"); input.put("confirmProfileSharing",true); input.put("tags",List.of("PUNCTUAL"));
        input.put("rating",6);
        error(owner.call("POST",path,input,key(),true),400,"VALIDATION_FAILED");
        input.put("rating",4);
        ok(owner.call("POST",path,input,key(),true));
        assertEquals(0,read(viewer,profilePath).path("ratingCount").asInt());
        ok(dev.call("POST",path,feedback("정확한 설명"),key(),true));
        var page=read(viewer,profilePath);
        String id=page.path("items").get(0).path("feedbackId").asText();
        String url=profilePath+"/"+id+"/visibility";
        var hide=Map.of("hidden",true);
        error(viewer.call("POST",url,hide,key(),true),404,"RESOURCE_NOT_FOUND");
        var command=key();
        ok(dev.call("POST",url,hide,command,true));
        ok(dev.call("POST",url,hide,command,true));
        var hidden=read(viewer,profilePath);
        assertEquals(0,hidden.path("items").size());
        assertEquals(4.0,hidden.path("averageRating").asDouble());
        assertEquals(1,hidden.path("ratingCount").asInt());
        assertTrue(read(dev,profilePath).path("items").get(0).path("hidden").asBoolean());
        ok(dev.call("POST",url,Map.of("hidden",false),key(),true));
        assertEquals(1,read(viewer,profilePath).path("items").size());
    }

    @Test void publicProfilesRequireBothSubmissionsAndRespectReportsAndVisibility() throws Exception {
        var f=finished();
        var dev=f.c().developer();
        var owner=f.c().owner();
        var viewer=member();
        String path=space(f.offer())+"/feedback";
        String developer="/developer-profiles/"+dev.id+"/feedback";
        String client="/developer-profiles/"+owner.id+"/feedback";
        error(viewer.call("GET",developer,null,null,false),404,"RESOURCE_NOT_FOUND");
        com.ssafy.scope.profile.ProfileFixtures.publish(dev::call,jdbc,profile(1,true));
        com.ssafy.scope.profile.ProfileFixtures.publish(owner::call,jdbc,profile(0,true));
        ok(owner.call("POST",path,feedback("검수 안내가 좋았어요."),key(),true));
        assertEquals(0,read(viewer,developer).path("items").size());
        assertEquals(0,read(dev,developer).path("items").size());
        ok(dev.call("POST",path,feedback("요구사항이 구체적이었어요."),key(),true));
        var page=read(viewer,developer+"?limit=1");
        assertTrue(page.path("nextCursor").isNull());
        var review=page.path("items").get(0);
        assertEquals("검수 안내가 좋았어요.",review.path("body").asText());
        assertEquals(3,review.size());
        assertFalse(page.toString().contains("workspaceId"));
        assertFalse(page.toString().contains("authorId"));
        assertFalse(page.toString().contains("구체적"));
        var id=review.path("feedbackId").asText();
        assertEquals(0,read(viewer,developer+"?cursor="+id).path("items").size());
        error(viewer.call("GET",developer+"?limit=0",null,null,false),400,"VALIDATION_FAILED");
        ok(dev.call("PUT","/members/me/profile",profile(3,false),key(),true));
        error(viewer.call("GET",developer,null,null,false),404,"RESOURCE_NOT_FOUND");
        com.ssafy.scope.profile.ProfileFixtures.publish(dev::call,jdbc,profile(4,true));
        var reason=Map.of("reason","ABUSE");
        var reportKey=key();
        error(viewer.call("POST",client+"/"+id+"/report",reason,key(),true),404,"RESOURCE_NOT_FOUND");
        error(owner.call("POST",developer+"/"+id+"/report",reason,key(),true),404,"RESOURCE_NOT_FOUND");
        ok(viewer.call("POST",developer+"/"+id+"/report",reason,reportKey,true));
        ok(viewer.call("POST",developer+"/"+id+"/report",reason,reportKey,true));
        assertEquals(0,read(viewer,developer).path("items").size());
        assertTrue(read(dev,path).path("received").isNull());
        assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM reports WHERE target_kind='REVIEW' AND target_id=? AND reporter_id=?",
                Integer.class,Long.parseLong(id),viewer.id));
        assertEquals(1,read(viewer,client).path("items").size());
        ok(owner.call("POST",path+"/report",reason,key(),true));
        assertEquals(0,read(viewer,client).path("items").size());
    }
}
