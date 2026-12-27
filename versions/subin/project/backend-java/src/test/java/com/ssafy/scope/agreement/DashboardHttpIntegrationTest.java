package com.ssafy.scope.agreement;
import java.util.*;import java.nio.file.*;import org.junit.jupiter.api.*;import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;import org.springframework.boot.test.context.SpringBootTest;import tools.jackson.databind.JsonNode;
import org.springframework.test.annotation.DirtiesContext;
import static org.junit.jupiter.api.Assertions.*;
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT, properties={
    "spring.profiles.active=db",
    // Dashboard scenarios share one loopback address while creating separate accounts.
    "app.security.login-attempts=10"
})
@EnabledIfEnvironmentVariable(named="RUN_DASHBOARD_INTEGRATION",matches="true")
// Each scenario signs multiple members in from loopback. Keep the production IP limit
// and isolate the counters between scenarios, including when test order changes.
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class DashboardHttpIntegrationTest extends AgreementFlowFixture {
 boolean publicRoute=false;
 Map<String,Object> scope(){return Map.of("title","합성 식당 메뉴·예약","brief","메뉴와 예약 사이트 의뢰","budgetMode","NEGOTIABLE","deadlineMode","NEGOTIABLE","items",List.of(Map.of("kind","FEATURE","audience","CUSTOMER","title","메뉴","text","메뉴 가격 표시","state","KNOWN"),Map.of("kind","CONDITION","audience","OWNER","title","예약 승인","text","사장님이 승인","state","KNOWN")));}
 JsonNode directInvite(Browser owner,Browser dev)throws Exception{var x=owner.call("POST","/drafts",scope(),key(),true);ok(x);var d=data(x);x=owner.call("POST","/drafts/"+d.path("draftId").asText()+"/direct-invitations",Map.of("developerLoginId",jdbc.queryForObject("SELECT login_id FROM members WHERE id=?",String.class,dev.id),"expectedDraftVersion",d.path("rowVersion").asLong(),"scopeHash",d.path("scopeHash").asText()),key(),true);assertEquals(201,x.statusCode(),x.body());return data(x);}
 JsonNode acceptDirect(Browser dev,JsonNode invite)throws Exception{var x=dev.call("POST","/invitations/"+invite.path("invitationId").asText()+"/accept",Map.of("snapshotHash",invite.path("snapshotHash").asText()),key(),true);ok(x);return data(x);}
 Flow direct(Browser owner,Browser dev)throws Exception{var invitation=directInvite(owner,dev);var a=acceptDirect(dev,invitation);var draft=invitation.path("draftSnapshot");var x=owner.call("PUT",space(a)+"/direct-contract-draft",Map.of("expectedEpoch",1,"amountWon",3010000,"durationDays",23,"items",draft.path("items").valueStream().map(i->Map.of("draftItemId",i.path("itemId").asText(),"text",i.path("text").asText(),"scopeType","INCLUDED")).toList()),key(),true);ok(x);return new Flow(new Case(owner,dev,draft,json.createObjectNode()),a,data(x));}
 @Override Flow flow()throws Exception{return publicRoute?super.flow():direct(member(),member());}
 @Override Map<String,Object> supplementBody(Flow f){if(publicRoute)return super.supplementBody(f);var d=f.draft();return Map.ofEntries(Map.entry("expectedDraftVersion",d.path("rowVersion").asLong()),Map.entry("expectedEpoch",d.path("stateEpoch").asLong()),Map.entry("taxType","INCLUDED"),Map.entry("startMode","AGREED_START"),Map.entry("reviewDays",3),Map.entry("recheckDays",2),Map.entry("reviewStartRule","SUBMISSION"),Map.entry("paymentClause","검수 후 지급"),Map.entry("additionalCosts","별도 합의"),Map.entry("sourceCodeClause","소스 인수"),Map.entry("defectSupportClause","30일 수정"),Map.entry("cancellationClause","별도 합의"),Map.entry("criteria",d.path("items").valueStream().map(i->Map.of("requirementId",i.path("requirementId").asText(),"inspectorType","CLIENT","method","웹에서 실행","expectedResult",i.path("text").asText(),"environmentNote","테스트 계정")).toList()));}
 JsonNode projects(Browser b,String query)throws Exception{var x=b.call("GET","/members/me/workspaces"+query,null,null,false);ok(x);return data(x);}
 JsonNode tasks(Browser b,String query)throws Exception{var x=b.call("GET","/members/me/tasks"+query,null,null,false);ok(x);return data(x);}
 JsonNode group(Browser b,Flow f)throws Exception{var page=tasks(b,"?workspaceId="+f.offer().path("workspaceId").asText());assertEquals(1,page.path("items").size(),page.toString());return page.path("items").get(0);}
 Set<String> codes(JsonNode g,String bucket){return g.path(bucket).valueStream().map(x->x.path("code").asText()).collect(java.util.stream.Collectors.toSet());}
 void has(Browser b,Flow f,String bucket,String code)throws Exception{var g=group(b,f);assertTrue(codes(g,bucket).contains(code),g.toString());}
 void export(String name,JsonNode value)throws Exception{var p=Path.of("target/dashboard-fixtures");Files.createDirectories(p);Files.writeString(p.resolve(name+".json"),json.writeValueAsString(value));}
 @Test void anonymousAndEmptyListsAreHandled()throws Exception{var b=new Browser();assertEquals(401,b.call("GET","/members/me/tasks",null,null,false).statusCode());var user=member();assertEquals(0,projects(user,"").path("items").size());assertEquals(0,tasks(user,"").path("items").size());}

 @Test void batchReadChangesOnlyOwnedNoticesAndPreservesSharedTasks() throws Exception {
    var client = member();
    var developer = member();
    var other = member();
    directInvite(client, developer);
    directInvite(client, developer);
    directInvite(client, other);

    String route = "/notifications/read";
    var page = data(developer.call("GET", "/notifications", null, null, false));
    assertEquals(50, page.path("batchReadLimit").asInt());
    var own = page.path("items");
    var foreign = data(other.call("GET", "/notifications", null, null, false)).path("items").get(0);
    String first = own.get(0).path("id").asText();
    String second = own.get(1).path("id").asText();
    var body = Map.of("notificationIds", List.of(first, second, first));
    var before = tasks(developer, "");
    assertEquals(2, before.path("items").size());
    error(developer.call("POST", route, body, null, false), 403, "CSRF_INVALID");
    error(developer.call("POST", route, Map.of("notificationIds", List.of()), null, true), 400, "VALIDATION_FAILED");
    error(developer.call("POST", route, Map.of("notificationIds", List.of("9223372036854775808")), null, true),
        400, "VALIDATION_FAILED");
    error(developer.call("POST", route, Map.of("notificationIds", List.of(first, foreign.path("id").asText())), null, true),
        404, "RESOURCE_NOT_FOUND");
    assertEquals(own, data(developer.call("GET", "/notifications", null, null, false)).path("items"));

    ok(developer.call("POST", route, body, null, true));
    var read = data(developer.call("GET", "/notifications", null, null, false)).path("items");
    assertFalse(read.get(0).path("readAt").isNull());
    assertEquals(read.get(0).path("readAt"), read.get(1).path("readAt"));
    ok(developer.call("POST", route, body, null, true));
    ok(developer.call("POST", "/notifications/" + first + "/read", null, null, true));
    assertEquals(read, data(developer.call("GET", "/notifications", null, null, false)).path("items"));
    assertEquals(foreign, data(other.call("GET", "/notifications", null, null, false)).path("items").get(0));
    assertEquals(before.path("items"), tasks(developer, "").path("items"));
 }
 @Test void directProjectIsScopedAndRoleSpecific()throws Exception{var f=flow();var c=projects(f.c().owner(),"");var d=projects(f.c().developer(),"");assertEquals("CLIENT",c.path("items").get(0).path("mySide").asText());assertEquals("DEVELOPER",d.path("items").get(0).path("mySide").asText());assertEquals("DIRECT_INVITATION",c.path("items").get(0).path("entryRoute").asText());has(f.c().owner(),f,"myTasks","PREPARE_CONTRACT");has(f.c().developer(),f,"waitingForOther","PREPARE_CONTRACT");export("ProjectsView",c);export("TasksView",tasks(f.c().owner(),""));}
 @Test void publicProjectUsesTheSameDashboard()throws Exception{publicRoute=true;var f=flow();assertEquals("POSTING",projects(f.c().owner(),"").path("items").get(0).path("entryRoute").asText());has(f.c().owner(),f,"myTasks","PREPARE_CONTRACT");has(f.c().developer(),f,"waitingForOther","PREPARE_CONTRACT");}
 @Test void negotiatingDashboardIdentifiesTheAcceptedEntryForBothParties() throws Exception {
    var direct = flow();
    assertContractEntry(direct, "DIRECT_INVITATION", direct.offer().path("invitationId").asText());

    publicRoute = true;
    var recruited = flow();
    assertContractEntry(recruited, "POSTING", recruited.c().application().path("applicationId").asText());
 }

 private void assertContractEntry(Flow flow, String route, String sourceId) throws Exception {
    assertFalse(sourceId.isBlank());
    String workspace = flow.offer().path("workspaceId").asText();
    var expected = json.valueToTree(Map.of("route", route, "sourceId", sourceId));
    for (var participant : List.of(flow.c().owner(), flow.c().developer())) {
        var project = projects(participant, "?phase=NEGOTIATING").path("items").valueStream()
                .filter(item -> workspace.equals(item.path("workspaceId").asText())).findFirst().orElseThrow();
        assertEquals(expected, project.path("contractEntry"));
        assertEquals(expected, group(participant, flow).path("contractEntry"));
    }
    error(member().call("GET", "/members/me/tasks?workspaceId=" + workspace, null, null, false),
            404, "RESOURCE_NOT_FOUND");
 }
 @Test void outsidersNeverReceiveProjectOrTaskData()throws Exception{var f=flow();var x=member();assertEquals(0,projects(x,"").path("items").size());assertEquals(0,tasks(x,"").path("items").size());error(x.call("GET","/members/me/tasks?workspaceId="+f.offer().path("workspaceId").asText(),null,null,false),404,"RESOURCE_NOT_FOUND");assertEquals(0,projects(x,"?memberId="+f.c().owner().id).path("items").size());}
 @Test void sameMemberCanBeClientAndDeveloperInDifferentProjects()throws Exception{var user=member();var first=direct(user,member());var second=direct(member(),user);assertEquals(2,projects(user,"").path("items").size());assertEquals(first.offer().path("workspaceId"),projects(user,"?side=CLIENT").path("items").get(0).path("workspaceId"));assertEquals(second.offer().path("workspaceId"),projects(user,"?side=DEVELOPER").path("items").get(0).path("workspaceId"));}
 @Test void projectPaginationHasNoDuplicates()throws Exception{var user=member();direct(user,member());direct(user,member());direct(user,member());var ids=new HashSet<String>();String cursor=null;do{var page=projects(user,"?limit=1"+(cursor==null?"":"&cursor="+cursor));assertEquals(1,page.path("items").size());assertTrue(ids.add(page.path("items").get(0).path("workspaceId").asText()));cursor=page.path("nextCursor").isNull()?null:page.path("nextCursor").asText();}while(cursor!=null);assertEquals(3,ids.size());}
 @Test void pendingDirectInviteIsAnActionOnlyForDeveloper()throws Exception{var owner=member();var dev=member();directInvite(owner,dev);assertEquals(0,projects(owner,"").path("items").size());var d=tasks(dev,"").path("items").get(0);var o=tasks(owner,"").path("items").get(0);assertTrue(codes(d,"myTasks").contains("RESPOND_DIRECT_INVITATION"));assertTrue(codes(o,"waitingForOther").contains("RESPOND_DIRECT_INVITATION"));assertEquals("DIRECT_INVITATION",d.path("scopeKind").asText());}
 @Test void selectionResponseIsShownBeforeWorkspaceExists()throws Exception{publicRoute=true;var c=scenario();var o=offer(c);var g=tasks(c.developer(),"").path("items").get(0);assertTrue(codes(g,"myTasks").contains("RESPOND_SELECTION_OFFER"));assertTrue(codes(tasks(c.owner(),"").path("items").get(0),"waitingForOther").contains("RESPOND_SELECTION_OFFER"));assertEquals(0,projects(c.owner(),"").path("items").size());ok(c.developer().call("POST",offerPath(o)+"/accept",acceptBody(c),key(),true));assertEquals(1,projects(c.owner(),"").path("items").size());assertTrue(tasks(c.developer(),"").path("items").valueStream().noneMatch(x->x.path("scopeKind").asText().equals("SELECTION_OFFER")));}
 @Test void supportRequestIsSeparateFromDirectContractInvitation()throws Exception{var owner=member();var dev=member();profile(dev,true);var p=posting(owner);var x=owner.call("POST","/postings/"+p.path("postingId").asText()+"/support-invitations",Map.of("postingRevisionId",p.path("postingRevisionId").asText(),"recipientId",Long.toString(dev.id),"message","지원해 주세요."),key(),true);assertEquals(201,x.statusCode(),x.body());var g=tasks(dev,"").path("items").get(0);assertEquals("SUPPORT_INVITATION",g.path("scopeKind").asText());assertTrue(codes(g,"myTasks").contains("SUBMIT_APPLICATION"));}
 @Test void mixedFeedCursorRemainsStableWhenCreationTimesTie()throws Exception{var owner=member();direct(owner,member());directInvite(owner,member());var dev=member();profile(dev,false);var p=posting(owner);var app=apply(dev,p,proposal(p,null),key());assertEquals(201,app.statusCode());offer(new Case(owner,dev,p,data(app)));jdbc.update("UPDATE workspaces w JOIN workspace_members m ON m.workspace_id=w.id SET w.created_at='2026-12-09 00:00:00' WHERE m.member_id=?",owner.id);jdbc.update("UPDATE invitations SET created_at='2026-12-09 00:00:00' WHERE sender_id=?",owner.id);jdbc.update("UPDATE selection_offers o JOIN postings p ON p.id=o.posting_id SET o.created_at='2026-12-09 00:00:00' WHERE p.owner_id=?",owner.id);var ids=new HashSet<String>();String cursor=null;do{var page=tasks(owner,"?limit=1"+(cursor==null?"":"&cursor="+cursor));assertEquals(1,page.path("items").size(),page.toString());var g=page.path("items").get(0);assertTrue(ids.add(g.path("scopeKind").asText()+g.path("scopeId").asText()));cursor=page.path("nextCursor").isNull()?null:page.path("nextCursor").asText();}while(cursor!=null);assertEquals(3,ids.size());}
 @Test void personalArchiveDoesNotCompleteOrHideSharedTasks() throws Exception {
    var f = flow();
    var owner = f.c().owner();
    var dev = f.c().developer();
    String id = f.offer().path("workspaceId").asText();
    String path = "/workspaces/" + id + "/my-archive";
    var before = data(owner.call("GET", "/workspaces/" + id, null, null, false));
    var ownerTasks = group(owner, f);
    var otherTasks = group(dev, f);
    var otherProjects = projects(dev, "").path("items");
    var archived = owner.call("PUT", path, Map.of("archived", true), null, true);
    ok(archived);
    assertEquals(id, data(archived).path("workspaceId").asText());
    assertTrue(data(archived).path("archived").asBoolean());
    String stamp = "SELECT archived_at FROM workspace_members WHERE workspace_id=? AND member_id=?";
    var archivedAt = jdbc.queryForObject(stamp, java.sql.Timestamp.class, id, owner.id);
    assertNotNull(archivedAt);
    ok(owner.call("PUT", path, Map.of("archived", true), null, true));
    assertEquals(archivedAt, jdbc.queryForObject(stamp, java.sql.Timestamp.class, id, owner.id));
    assertEquals(0, projects(owner, "").path("items").size());
    assertEquals(1, projects(owner, "?archive=ONLY").path("items").size());
    assertTrue(projects(owner, "?archive=ALL").path("items").get(0).path("archived").asBoolean());
    assertEquals(otherProjects, projects(dev, "").path("items"));
    assertEquals(ownerTasks, group(owner, f));
    assertEquals(otherTasks, group(dev, f));
    has(owner, f, "myTasks", "PREPARE_CONTRACT");
    ok(dev.call("PUT", path, Map.of("archived", true), null, true));
    for (int i = 0; i < 2; i++) {
        var restore = owner.call("PUT", path, Map.of("archived", false), null, true);
        ok(restore);
        assertFalse(data(restore).path("archived").asBoolean());
    }
    assertEquals(1, projects(owner, "").path("items").size());
    assertEquals(0, projects(owner, "?archive=ONLY").path("items").size());
    assertEquals(1, projects(dev, "?archive=ONLY").path("items").size());
    assertEquals(before, data(owner.call("GET", "/workspaces/" + id, null, null, false)));
 }

 @Test void archiveRejectsOutsidersAndForgedInputs() throws Exception {
    publicRoute = true;
    var f = flow();
    var owner = f.c().owner();
    String path = "/workspaces/" + f.offer().path("workspaceId").asText() + "/my-archive";
    var archive = Map.of("archived", true);
    error(member().call("PUT", path, archive, null, true), 404, "RESOURCE_NOT_FOUND");
    error(owner.call("PUT", "/workspaces/0/my-archive", archive, null, true), 404, "RESOURCE_NOT_FOUND");
    error(owner.call("PUT", path, archive, null, false), 403, "CSRF_INVALID");
    for (var invalid : List.of(Map.of(), Map.of("archived", "true"), Map.of("archived", 1),
            Map.of("archived", true, "memberId", f.c().developer().id))) {
        error(owner.call("PUT", path, invalid, null, true), 400, "VALIDATION_FAILED");
    }
    assertEquals(0, projects(owner, "?archive=ONLY").path("items").size());
    ok(owner.call("PUT", path, archive, null, true));
    assertEquals(1, projects(owner, "?archive=ONLY").path("items").size());
    assertEquals(1, projects(f.c().developer(), "").path("items").size());
 }
 @Test void pendingContractReversesWhoseActionItIs()throws Exception{var f=complete(flow());var p=submit(f,proposal(f));has(f.c().developer(),f,"myTasks","REVIEW_CONTRACT");has(f.c().owner(),f,"waitingForOther","REVIEW_CONTRACT");ok(f.c().developer().call("POST",pp(p)+"/accept",decision(p),key(),true));has(f.c().developer(),f,"myTasks","DEVELOP_AND_DELIVER");has(f.c().owner(),f,"waitingForOther","DEVELOP_AND_DELIVER");}
 @Test void expiredAndEpochStaleContractsNeverInviteAnApproval()throws Exception{var f=complete(flow());var p=proposal(f);var body=submitBody(p);body.put("expiresAt",java.time.OffsetDateTime.now(java.time.ZoneOffset.UTC).plusSeconds(2).toString());var sent=f.c().owner().call("POST",pp(p)+"/submit",body,key(),true);ok(sent);Thread.sleep(2200);has(f.c().owner(),f,"myTasks","REVISE_EXPIRED_OR_STALE_PROPOSAL");assertFalse(codes(group(f.c().developer(),f),"myTasks").contains("REVIEW_CONTRACT"));assertTrue(group(f.c().owner(),f).path("myTasks").get(0).path("overdue").asBoolean());var other=complete(flow());var pending=submit(other,proposal(other));jdbc.update("UPDATE workspaces SET state_epoch=state_epoch+1 WHERE id=?",other.offer().path("workspaceId").asLong());has(other.c().owner(),other,"myTasks","REVISE_EXPIRED_OR_STALE_PROPOSAL");}

 @Test void newContractCopyRemovesOldConsentTask()throws Exception{var f=complete(flow());var p=submit(f,proposal(f));var x=f.c().owner().call("POST",draftPath(f.draft())+"/copy",Map.of("expectedEpoch",p.path("stateEpoch").asLong()),key(),true);assertEquals(201,x.statusCode());has(f.c().owner(),f,"myTasks","PREPARE_CONTRACT");assertFalse(codes(group(f.c().developer(),f),"myTasks").contains("REVIEW_CONTRACT"));}
 @Test void changedContractUpdatesAmountAndResponsibility()throws Exception{var a=active();var r=request(a);has(a.flow().c().developer(),a.flow(),"myTasks","DISCUSS_REQUEST");var p=sendChange(a,changeDraft(a,r,200000,3));has(a.flow().c().owner(),a.flow(),"myTasks","REVIEW_CHANGE");has(a.flow().c().developer(),a.flow(),"waitingForOther","REVIEW_CHANGE");approve(a,p);var head=projects(a.flow().c().owner(),"").path("items").get(0);assertEquals(3210000,head.path("agreedAmountWon").asLong());assertEquals(2,head.path("contractVersion").asInt());}
 @Test void submittedDeliveryAsksDeveloperToRequestReview()throws Exception{var a=active();submitDelivery(a,delivery(a,null,List.of()));has(a.flow().c().developer(),a.flow(),"myTasks","REQUEST_REVIEW");}

 @Test void ordinaryCorrectionStartIsIdempotentAndVisibleToBothSides() throws Exception {
    var a = active();
    var client = a.flow().c().owner();
    var developer = a.flow().c().developer();
    var request = request(a);
    String path = rp(request);
    String events = path + "/events";
    long epoch = request.path("stateEpoch").asLong();
    var classified = developer.call("PATCH", path + "/classification", Map.of(
            "expectedEpoch", epoch, "expectedVersion", request.path("rowVersion").asLong(),
            "kind", "CORRECTION"), key(), true);
    ok(classified);
    long version = data(classified).path("rowVersion").asLong();
    var start = Map.of("expectedEpoch", epoch, "expectedVersion", version, "action", "START_WORK");
    error(client.call("POST", events, start, key(), true), 403, "ACTION_NOT_ALLOWED");
    String startKey = key();
    var started = developer.call("POST", events, start, startKey, true);
    ok(started);
    assertEquals("IN_PROGRESS", data(started).path("status").asText());
    assertEquals(version + 1, data(started).path("rowVersion").asLong());
    var replay = developer.call("POST", events, start, startKey, true);
    ok(replay);
    assertEquals(data(started), data(replay));
    error(developer.call("POST", events, start, key(), true), 409, "STALE_REVISION");
    error(developer.call("POST", events, Map.of("expectedEpoch", epoch, "expectedVersion", version + 1,
            "action", "START_WORK"), key(), true), 409, "STATE_CONFLICT");
    error(client.call("POST", path + "/cancel", Map.of("expectedVersion", version + 1), key(), true),
            409, "STALE_REVISION");
    has(developer, a.flow(), "myTasks", "DISCUSS_REQUEST");
    has(client, a.flow(), "waitingForOther", "DISCUSS_REQUEST");
    String note = "모바일 360px에서 취소 버튼을 확인했습니다.";
    var submit = Map.of("expectedEpoch", epoch, "expectedVersion", version + 1, "action", "SUBMIT_RESULT", "note", note);
    error(developer.call("POST", events, submit, startKey, true), 409, "IDEMPOTENCY_CONFLICT");
    var submitted = developer.call("POST", events, submit, key(), true);
    ok(submitted);
    has(client, a.flow(), "myTasks", "DISCUSS_REQUEST");
    has(developer, a.flow(), "waitingForOther", "DISCUSS_REQUEST");
    for (var viewer : List.of(client, developer)) {
        var reopened = viewer.call("GET", path, null, null, false);
        ok(reopened);
        assertEquals("AWAITING_CHECK", data(reopened).path("status").asText());
    }
    var completed = client.call("POST", events, Map.of("expectedEpoch", epoch,
            "expectedVersion", version + 2, "action", "CONFIRM"), key(), true);
    ok(completed);
    assertEquals("DONE", data(completed).path("status").asText());
    var history = client.call("GET", events, null, null, false);
    var other = developer.call("GET", events, null, null, false);
    ok(history);
    ok(other);
    assertEquals(data(history), data(other));
    var items = data(history).path("items");
    assertEquals(List.of("CONFIRM", "SUBMIT_RESULT", "START_WORK", "CLASSIFIED"),
            items.valueStream().map(event -> event.path("type").asText()).toList());
    assertEquals(note, items.get(1).path("detail").path("note").asText());
    assertEquals(items.get(2).path("actorId"), items.get(1).path("actorId"));
    assertNotEquals(items.get(1).path("actorId"), items.get(0).path("actorId"));
    assertEquals(a.agreement(), current(a).agreement());
    assertEquals(0, jdbc.queryForObject("SELECT COUNT(*) FROM inspections WHERE workspace_id=?", Integer.class,
            a.flow().offer().path("workspaceId").asLong()));
 }
 @Test void manualCorrectionKeepsTheSameContractAndNeedsClientConfirmation() throws Exception {
    var a = active();
    var client = a.flow().c().owner();
    var developer = a.flow().c().developer();
    var request = request(a);
    String path = rp(request);
    var classified = developer.call("PATCH", path + "/classification", Map.of(
            "expectedEpoch", request.path("stateEpoch").asLong(), "expectedVersion", request.path("rowVersion").asLong(),
            "kind", "CORRECTION"), key(), true);
    ok(classified);
    var correction = data(classified);
    var submitted = developer.call("POST", path + "/events", Map.of(
            "expectedEpoch", correction.path("stateEpoch").asLong(), "expectedVersion", correction.path("rowVersion").asLong(),
            "action", "SUBMIT_RESULT", "note", "원래 조건대로 보완", "evidenceUrl", "https://example.com/synthetic"), key(), true);
    ok(submitted);
    var waiting = data(submitted);
    assertEquals("AWAITING_CHECK", waiting.path("status").asText());
    var confirm = Map.of("expectedEpoch", waiting.path("stateEpoch").asLong(), "expectedVersion", waiting.path("rowVersion").asLong(),
            "action", "CONFIRM");
    error(developer.call("POST", path + "/events", confirm, key(), true), 403, "ACTION_NOT_ALLOWED");
    var completed = client.call("POST", path + "/events", confirm, key(), true);
    ok(completed);
    assertEquals("DONE", data(completed).path("status").asText());
    assertEquals(request.path("workRequestId"), data(completed).path("workRequestId"));
    assertEquals(a.agreement(), current(a).agreement());
    assertEquals(0, jdbc.queryForObject("SELECT COUNT(*) FROM inspections WHERE workspace_id=?", Integer.class,
            a.flow().offer().path("workspaceId").asLong()));
    var history = client.call("GET", path + "/events", null, null, false);
    ok(history);
    assertEquals(List.of("CONFIRM", "SUBMIT_RESULT", "CLASSIFIED"),
            data(history).path("items").valueStream().map(event -> event.path("type").asText()).toList());
 }
 @Test void inspectionAndCorrectionThenRedeliveryGuideTheRightSide()throws Exception{var a=changed();var i=reviewing(a);has(a.flow().c().owner(),a.flow(),"myTasks","INSPECT_DELIVERY");var failed=observe(a,i,"FAIL");has(a.flow().c().owner(),a.flow(),"myTasks","REQUEST_CORRECTION");var fixed=corrections(a,failed);has(a.flow().c().developer(),a.flow(),"myTasks","REDELIVER");var d=delivery(a,fixed.path("delivery"),fixEntries(fixed));has(a.flow().c().developer(),a.flow(),"myTasks","FINISH_DELIVERY");review(a,submitDelivery(a,d));has(a.flow().c().owner(),a.flow(),"myTasks","INSPECT_DELIVERY");}
 @Test void allPassedInspectionShowsAcceptanceAsNextAction()throws Exception{var a=active();observe(a,reviewing(a),"PASS");has(a.flow().c().owner(),a.flow(),"myTasks","ACCEPT_INSPECTION");}
 @Test void settlementPaymentAndCompletionAdvanceWithoutOldTasks()throws Exception{var r=ready(true);has(r.a().flow().c().owner(),r.a().flow(),"myTasks","START_SETTLEMENT");var s=open(r);has(r.a().flow().c().owner(),r.a().flow(),"myTasks","RECORD_PAYMENT");s=pay(r,s,3210000,null);has(r.a().flow().c().developer(),r.a().flow(),"myTasks","CONFIRM_RECEIPT");has(r.a().flow().c().owner(),r.a().flow(),"waitingForOther","CONFIRM_RECEIPT");s=received(r,s,"CONFIRM",null);has(r.a().flow().c().owner(),r.a().flow(),"myTasks","COMPLETE_SETTLEMENT");s=settled(r,s);has(r.a().flow().c().owner(),r.a().flow(),"myTasks","COMPLETE_PROJECT");closed(r,s);assertEquals(0,tasks(r.a().flow().c().owner(),"").path("items").size());assertEquals("VIEW_HISTORY",projects(r.a().flow().c().owner(),"?phase=CLOSED_NORMAL").path("items").get(0).path("nextAction").path("code").asText());}
 @Test void paymentDisputeDoesNotTellDeveloperToConfirmReplacedRecord()throws Exception{var r=ready(false);var s=pay(r,open(r),3210000,null);String old=s.path("payments").get(0).path("paymentRecordId").asText();s=received(r,s,"DISPUTE","입금일을 확인해 주세요.");has(r.a().flow().c().owner(),r.a().flow(),"myTasks","CORRECT_PAYMENT");s=pay(r,s,3210000,old);has(r.a().flow().c().developer(),r.a().flow(),"myTasks","CONFIRM_RECEIPT");}
 @Test void restrictedActorCanReadButDoesNotGetEnabledWriteActions()throws Exception{var f=flow();jdbc.update("UPDATE members SET status='RESTRICTED' WHERE id=?",f.c().owner().id);var g=group(f.c().owner(),f);assertFalse(g.path("myTasks").get(0).path("canAct").asBoolean());assertFalse(g.path("notices").isEmpty());assertEquals(1,projects(f.c().owner(),"").path("items").size());}

 @Test void memberAndPostingReportsRetainEvidenceAndLinkedAdministratorActions() throws Exception {
    var a=active();
    var flow=a.flow();
    var client=flow.c().owner();
    var developer=flow.c().developer();
    var outsider=member();
    var posting=posting(client);
    String target=Long.toString(client.id);
    var report=Map.of("targetKind","MEMBER","targetId",target,"reasonCode","ABUSE","description","합성 회원 신고",
            "evidenceUrl","https://example.test/member");
    error(outsider.call("POST","/reports",report,key(),true),404,"RESOURCE_NOT_FOUND");
    error(client.call("POST","/reports",report,key(),true),404,"RESOURCE_NOT_FOUND");
    var received=developer.call("POST","/reports",report,key(),true);
    assertEquals(201,received.statusCode(),received.body());
    String reportId=data(received).path("reportId").asText();
    assertEquals(reportId,data(developer.call("POST","/reports",report,key(),true)).path("reportId").asText());
    var postingReport=Map.of("targetKind","POSTING","targetId",posting.path("postingId").asText(),"reasonCode","SPAM",
            "expectedPostingRevisionId",posting.path("postingRevisionId").asText(),"evidenceUrl","https://example.test/posting");
    var postReceipt=developer.call("POST","/reports",postingReport,key(),true);
    assertEquals(201,postReceipt.statusCode(),postReceipt.body());
    String postReportId=data(postReceipt).path("reportId").asText();
    assertEquals(403,developer.call("GET","/admin/reports",null,null,false).statusCode());
    long operatorId=member().id;
    String login=jdbc.queryForObject("SELECT login_id FROM members WHERE id=?",String.class,operatorId);
    jdbc.update("UPDATE members SET account_type='ADMIN',auth_version=auth_version+1 WHERE id=?",operatorId);
    var operator=new Browser();
    operator.token();
    ok(operator.call("POST","/sessions",Map.of("loginId",login,"password","Synthetic-matching-password!"),null,true));
    operator.token();
    var pending=data(operator.call("GET","/admin/reports?targetKind=MEMBER&status=RECEIVED",null,null,false)).path("items").valueStream()
            .filter(item->item.path("reportId").asText().equals(reportId)).findFirst().orElseThrow();
    assertEquals("https://example.test/member",pending.path("evidenceUrl").asText());
    assertEquals("MEMBER",pending.path("restrictionTargetKind").asText());
    var wrong=Map.of("targetKind","MEMBER","targetId",Long.toString(developer.id),"expectedStatus","ACTIVE","newStatus","RESTRICTED",
            "reason","잘못된 대상","reportId",reportId);
    error(operator.call("POST","/admin/restrictions",wrong,key(),true),400,"VALIDATION_FAILED");
    var restrict=Map.of("targetKind","MEMBER","targetId",target,"expectedStatus","ACTIVE","newStatus","RESTRICTED",
            "reason","신고 처리 제한","reportId",reportId);
    String actionKey=key();
    var restriction=operator.call("POST","/admin/restrictions",restrict,actionKey,true);
    ok(restriction);
    assertEquals(data(restriction),data(operator.call("POST","/admin/restrictions",restrict,actionKey,true)));
    ok(operator.call("POST","/admin/restrictions",Map.of("targetKind","MEMBER","targetId",target,"expectedStatus","RESTRICTED",
            "newStatus","ACTIVE","reason","신고 처리 해제","reportId",reportId),key(),true));
    var handled=data(operator.call("GET","/admin/reports?targetKind=MEMBER&status=RESOLVED",null,null,false)).path("items").valueStream()
            .filter(item->item.path("reportId").asText().equals(reportId)).findFirst().orElseThrow();
    assertEquals("RESTRICTION",handled.path("resolution").asText());
    assertEquals(List.of("TRADE_RESTRICTED","TRADE_RESTRICTION_RELEASED"),handled.path("actions").valueStream().map(item->item.path("actionCode").asText()).toList());
    assertEquals(List.of("신고 처리 제한","신고 처리 해제"),handled.path("actions").valueStream().map(item->item.path("reason").asText()).toList());
    ok(operator.call("POST","/admin/reports/"+postReportId+"/resolve",Map.of("resolution","GUIDANCE","reason","안내 기록"),key(),true));
    var handledPosting=data(operator.call("GET","/admin/reports?targetKind=POSTING&status=RESOLVED",null,null,false)).path("items").valueStream()
            .filter(item->item.path("reportId").asText().equals(postReportId)).findFirst().orElseThrow();
    assertEquals("https://example.test/posting",handledPosting.path("evidenceUrl").asText());
    assertEquals("GUIDANCE",handledPosting.path("resolution").asText());
    assertEquals("안내 기록",handledPosting.path("actions").get(0).path("reason").asText());
    assertEquals(404,operator.call("GET",space(flow.offer())+"/agreement",null,null,false).statusCode());
 }

 @Test void adminRestrictionPreservesExistingWorkAndReleaseKeepsRecruitmentPaused() throws Exception {
    var active = active();
    var flow = active.flow();
    var client = flow.c().owner();
    var developer = flow.c().developer();
    var posting = posting(client);
    long postingId = posting.path("postingId").asLong();
    long shortPostingId = posting(client).path("postingId").asLong();
    long operatorId = member().id;
    String login = jdbc.queryForObject("SELECT login_id FROM members WHERE id=?", String.class, operatorId);
    jdbc.update("UPDATE members SET account_type='ADMIN', auth_version=auth_version+1 WHERE id=?", operatorId);
    var operator = new Browser();
    operator.token();
    ok(operator.call("POST", "/sessions", Map.of("loginId", login, "password", "Synthetic-matching-password!"), null, true));
    operator.token();
    String endpoint = "/admin/restrictions";
    var command = Map.of("targetKind", "MEMBER", "targetId", Long.toString(client.id),
            "expectedStatus", "ACTIVE", "newStatus", "RESTRICTED", "reason", "합성 제한 사유");
    assertEquals(403, developer.call("POST", endpoint, command, key(), true).statusCode());
    String restrictionKey = key();
    var restricted = operator.call("POST", endpoint, command, restrictionKey, true);
    ok(restricted);
    assertEquals(2, data(restricted).path("pausedOrExpiredPostingCount").asInt());
    assertEquals(data(restricted), data(operator.call("POST", endpoint, command, restrictionKey, true)));
    assertEquals("합성 제한 사유", jdbc.queryForObject("""
            SELECT reason FROM admin_actions WHERE admin_id=? AND target_kind='MEMBER' AND target_id=? AND action_code='TRADE_RESTRICTED'
            """, String.class, operatorId, client.id));
    error(client.call("POST", "/drafts", scope(), key(), true), 403, "NEW_TRADE_NOT_ALLOWED");
    assertEquals(404, operator.call("GET", space(flow.offer()) + "/agreement", null, null, false).statusCode());

    var inspection = observe(active, reviewing(active), "PASS");
    assertTrue(group(client, flow).path("myTasks").valueStream()
            .anyMatch(task -> task.path("code").asText().equals("ACCEPT_INSPECTION") && task.path("canAct").asBoolean()));
    var accepted = client.call("POST", ip(inspection) + "/accept", acceptBody(inspection), key(), true);
    ok(accepted);
    open(new Ready(current(active), data(accepted)));

    assertEquals(1, jdbc.update("UPDATE postings SET recruit_deadline=DATE_SUB(UTC_TIMESTAMP(6),INTERVAL 1 SECOND) WHERE id=? AND status='PAUSED'", shortPostingId));
    var release = operator.call("POST", endpoint, Map.of("targetKind", "MEMBER", "targetId", Long.toString(client.id),
            "expectedStatus", "RESTRICTED", "newStatus", "ACTIVE", "reason", "합성 해제 사유"), key(), true);
    ok(release);
    assertEquals(1, data(release).path("pausedOrExpiredPostingCount").asInt());
    assertEquals("EXPIRED", jdbc.queryForObject("SELECT status FROM postings WHERE id=?", String.class, shortPostingId));
    var expiredPosting = client.call("GET", "/postings/" + shortPostingId, null, null, false);
    ok(expiredPosting);
    assertEquals("EXPIRED", data(expiredPosting).path("status").asText());
    var currentPosting = client.call("GET", "/postings/" + postingId, null, null, false);
    ok(currentPosting);
    assertEquals("PAUSED", data(currentPosting).path("status").asText());
 }
 @Test void inactiveCounterpartDoesNotExposeActionAsReady()throws Exception{var f=flow();jdbc.update("UPDATE members SET status='WITHDRAWN' WHERE id=?",f.c().developer().id);assertFalse(group(f.c().owner(),f).path("myTasks").get(0).path("canAct").asBoolean());}
 @Test void expiredAndChangedInvitesDisappearWithoutReadMutations()throws Exception{var owner=member();var dev=member();var i=directInvite(owner,dev);jdbc.update("UPDATE invitations SET expires_at=UTC_TIMESTAMP(6)-INTERVAL 1 SECOND WHERE id=?",i.path("invitationId").asLong());assertEquals(0,tasks(dev,"").path("items").size());assertEquals("PENDING",jdbc.queryForObject("SELECT status FROM invitations WHERE id=?",String.class,i.path("invitationId").asLong()));}
 @Test void readingListsDoesNotWriteAuditVersionsOrCompleteAnything()throws Exception{var f=complete(flow());var p=submit(f,proposal(f));long epoch=jdbc.queryForObject("SELECT state_epoch FROM workspaces WHERE id=?",Long.class,f.offer().path("workspaceId").asLong());int audits=jdbc.queryForObject("SELECT COUNT(*) FROM audit_events",Integer.class);for(int n=0;n<3;n++){projects(f.c().owner(),"");tasks(f.c().developer(),"");}assertEquals(epoch,jdbc.queryForObject("SELECT state_epoch FROM workspaces WHERE id=?",Long.class,f.offer().path("workspaceId").asLong()));assertEquals(audits,jdbc.queryForObject("SELECT COUNT(*) FROM audit_events",Integer.class));assertEquals("PENDING",jdbc.queryForObject("SELECT status FROM proposals WHERE id=?",String.class,p.path("proposalId").asLong()));}
 @Test void invalidFiltersAndCursorsAreRejected()throws Exception{var user=member();for(String q:List.of("?side=ADMIN","?phase=BOGUS","?archive=BOGUS","?limit=0","?limit=51","?cursor=-1"))error(user.call("GET","/members/me/workspaces"+q,null,null,false),400,"VALIDATION_FAILED");for(String q:List.of("?side=ADMIN","?limit=51","?cursor=broken","?cursor="+"a".repeat(201)))error(user.call("GET","/members/me/tasks"+q,null,null,false),400,"VALIDATION_FAILED");}
 @Test void draftSourceRenameDoesNotChangeFrozenDirectTitle()throws Exception{var f=flow();String title=projects(f.c().owner(),"").path("items").get(0).path("title").asText();jdbc.update("UPDATE project_drafts SET title='후에 변조한 원본 제목' WHERE owner_id=?",f.c().owner().id);assertEquals(title,projects(f.c().owner(),"").path("items").get(0).path("title").asText());}
 JsonNode help(Active a,JsonNode i)throws Exception{var x=a.flow().c().owner().call("POST",ip(i)+"/help-requests",Map.of("expectedVersion",i.path("rowVersion").asLong(),"expectedEpoch",i.path("stateEpoch").asLong(),"criterionIds",List.of(i.path("criteria").get(0).path("criterionId").asText())),key(),true);assertEquals(201,x.statusCode(),x.body());return data(x);}
 @Test void helpRequestAndReplySwitchResponsibility()throws Exception{var a=active();var i=observe(a,reviewing(a),"BLOCKED");var h=help(a,i);has(a.flow().c().developer(),a.flow(),"myTasks","PROVIDE_REVIEW_HELP");has(a.flow().c().owner(),a.flow(),"waitingForOther","PROVIDE_REVIEW_HELP");var x=a.flow().c().developer().call("POST","/inspection-help/"+h.path("helpRequestId").asText()+"/responses",Map.of("expectedVersion",h.path("rowVersion").asLong(),"expectedInspectionVersion",h.path("inspectionVersion").asLong(),"expectedEpoch",h.path("stateEpoch").asLong(),"instructions","테스트 계정으로 접속하세요.","evidenceText","테스트 확인 안내"),key(),true);ok(x);has(a.flow().c().owner(),a.flow(),"myTasks","RECHECK_AFTER_HELP");}
 @Test void resolvedObservationRemovesOldHelpResponseTask()throws Exception{var a=active();var i=observe(a,reviewing(a),"BLOCKED");help(a,i);var current=data(a.flow().c().owner().call("GET",ip(i),null,null,false));observe(a,current,"PASS");assertFalse(codes(group(a.flow().c().developer(),a.flow()),"myTasks").contains("PROVIDE_REVIEW_HELP"));has(a.flow().c().owner(),a.flow(),"myTasks","ACCEPT_INSPECTION");}
 @Test void reviewDeadlineWarningDoesNotAutomaticallyAcceptInspection()throws Exception{var a=active();reviewing(a);jdbc.update("UPDATE workspaces SET review_deadline_at=UTC_TIMESTAMP(6)-INTERVAL 1 SECOND WHERE id=?",a.flow().offer().path("workspaceId").asLong());var g=group(a.flow().c().owner(),a.flow());assertTrue(g.path("myTasks").get(0).path("overdue").asBoolean());assertEquals("REVIEWING",g.path("phase").asText());}
 @Test void removingMembershipRemovesListAndTaskAccess()throws Exception{var f=flow();jdbc.update("DELETE FROM workspace_members WHERE workspace_id=? AND member_id=?",f.offer().path("workspaceId").asLong(),f.c().owner().id);assertEquals(0,projects(f.c().owner(),"").path("items").size());assertEquals(0,tasks(f.c().owner(),"").path("items").size());error(f.c().owner().call("GET","/members/me/tasks?workspaceId="+f.offer().path("workspaceId").asText(),null,null,false),404,"RESOURCE_NOT_FOUND");}

 @Test void closeDirectNegotiationIsPrivateAndReplayable() throws Exception {
    var f=complete(flow());
    var pending=submit(f,proposal(f));
    var owner=f.c().owner();
    var dev=f.c().developer();
    String id=f.offer().path("workspaceId").asText();
    String path=space(f.offer())+"/negotiation-close";
    String k=key();
    var reason=Map.of("reason","  예산 재검토  ");
    error(member().call("POST",path,reason,key(),true),404,"RESOURCE_NOT_FOUND");
    error(dev.call("POST",path,reason,key(),false),403,"CSRF_INVALID");
    error(dev.call("POST",path,reason,null,true),400,"VALIDATION_FAILED");
    error(owner.call("POST",path,Map.of("reason",123),key(),true),400,"VALIDATION_FAILED");
    error(owner.call("POST",path,Map.of("reason","사유","actorId",dev.id),key(),true),400,"VALIDATION_FAILED");
    error(owner.call("POST",path,Map.of("reason","  "),key(),true),400,"VALIDATION_FAILED");
    error(owner.call("POST",path,Map.of("reason","가".repeat(501)),key(),true),400,"VALIDATION_FAILED");
    error(dev.call("POST",path,Map.of("reason","재검토","expectedEpoch",0),key(),true),409,"STALE_REVISION");
    var res=dev.call("POST",path,reason,k,true);
    ok(res);
    assertEquals("NEGOTIATION_CLOSED",data(res).path("phase").asText());
    assertFalse(res.body().contains("예산 재검토"));
    assertEquals(data(res),data(dev.call("POST",path,reason,k,true)));
    error(dev.call("POST",path,Map.of("reason","다른 이유"),k,true),409,"IDEMPOTENCY_CONFLICT");
    error(owner.call("POST",path,reason,key(),true),409,"STATE_CONFLICT");
    assertEquals("STALE",jdbc.queryForObject("SELECT status FROM proposals WHERE workspace_id=?",String.class,id));
    assertEquals(409,dev.call("POST",pp(pending)+"/accept",decision(pending),key(),true).statusCode());
    assertEquals(1,jdbc.queryForObject("SELECT COUNT(*) FROM notifications WHERE event_key=? AND recipient_id=?",Integer.class,"NEGOTIATION_CLOSED:"+id,owner.id));
    assertEquals("예산 재검토",jdbc.queryForObject("SELECT details_json->>'$.reason' FROM audit_events WHERE event_key=?",String.class,"NEGOTIATION_CLOSED:"+id));
    for(var b:List.of(owner,dev)){
        assertTrue(tasks(b,"?workspaceId="+id).path("items").isEmpty());
        assertEquals("NEGOTIATION_CLOSED",projects(b,"").path("items").get(0).path("phase").asText());
    }
    var draftId=jdbc.queryForObject("SELECT i.draft_id FROM invitations i JOIN workspaces w ON w.source_invitation_id=i.id WHERE w.id=?",Long.class,id);
    var draft=data(owner.call("GET","/drafts/"+draftId,null,null,false));
    assertTrue(draft.path("editable").asBoolean(),draft.toString());
    var retry=owner.call("POST","/drafts/"+draftId+"/direct-invitations",Map.of(
        "developerLoginId",jdbc.queryForObject("SELECT login_id FROM members WHERE id=?",String.class,dev.id),
        "expectedDraftVersion",draft.path("rowVersion").asLong(),"scopeHash",draft.path("scopeHash").asText()),key(),true);
    assertEquals(201,retry.statusCode(),retry.body());
 }

 @Test void closeSelectionRestoresOnlyItsSlot() throws Exception {
    var c=scenario();
    var other=member();
    profile(other,false);
    var submitted=apply(other,c.posting(),proposal(c.posting(),null),key());
    assertEquals(201,submitted.statusCode(),submitted.body());
    var second=new Case(c.owner(),other,c.posting(),data(submitted));
    var first=accepted(refresh(c));
    String path=space(first)+"/negotiation-close";
    var reason=Map.of("reason","조건 불일치");
    var k=key();
    var res=c.owner().call("POST",path,reason,k,true);
    ok(res);
    assertEquals("OPEN",data(res).path("postingStatus").asText());
    assertEquals("CLOSED",jdbc.queryForObject("SELECT status FROM applications WHERE id=?",String.class,c.application().path("applicationId").asText()));
    assertEquals("SUBMITTED",refresh(second).application().path("status").asText());
    var next=accepted(refresh(second));
    assertNotEquals(first.path("workspaceId"),next.path("workspaceId"));
    assertEquals(data(res),data(c.owner().call("POST",path,reason,k,true)));
    String endedId = first.path("workspaceId").asText();
    var archived = c.developer().call("PUT", space(first) + "/my-archive", Map.of("archived", true), null, true);
    ok(archived);
    String scoped = "?workspaceId=" + endedId + "&archive=ALL&limit=1";
    for (var participant : List.of(c.owner(), c.developer())) {
        var matches = projects(participant, scoped);
        assertEquals(1, matches.path("items").size());
        var closed = matches.path("items").get(0);
        assertEquals(endedId, closed.path("workspaceId").asText());
        assertEquals("NEGOTIATION_CLOSED", closed.path("phase").asText());
        assertTrue(matches.path("nextCursor").isNull());
        assertTrue(tasks(participant, "?workspaceId=" + endedId).path("items").isEmpty());
    }
    assertTrue(projects(c.developer(), scoped).path("items").get(0).path("archived").asBoolean());
    assertTrue(projects(other, scoped).path("items").isEmpty());
    error(other.call("GET", space(first) + "/history", null, null, false), 404, "RESOURCE_NOT_FOUND");
    var posting=c.posting().path("postingId").asText();
    assertEquals("MATCHED",jdbc.queryForObject("SELECT status FROM postings WHERE id=?",String.class,posting));
    jdbc.update("UPDATE postings SET recruit_deadline=UTC_TIMESTAMP(6)-INTERVAL 1 DAY WHERE id=?",posting);
    var expired=other.call("POST",space(next)+"/negotiation-close",reason,key(),true);
    ok(expired);
    assertEquals("EXPIRED",data(expired).path("postingStatus").asText());
 }

 @Test void closeNegotiationRejectsConfirmedContract() throws Exception {
    var f=active().flow();
    error(f.c().owner().call("POST",space(f.offer())+"/negotiation-close",Map.of("reason","종료"),key(),true),409,"STATE_CONFLICT");
    assertEquals("DEVELOPING",projects(f.c().developer(),"").path("items").get(0).path("phase").asText());
 }

 @Test void closeRollsBackIfPostingChangedAndNeverPublishesRestrictedPosting() throws Exception {
    var c=scenario();
    var offer=accepted(c);
    String id=offer.path("workspaceId").asText();
    String posting=c.posting().path("postingId").asText();
    String path=space(offer)+"/negotiation-close";
    var command=Map.of("reason","예산 문제","expectedEpoch",1);
    var k=key();
    jdbc.update("UPDATE postings SET status='PAUSED',is_restricted=1 WHERE id=?",posting);
    error(c.owner().call("POST",path,command,k,true),409,"STATE_CONFLICT");
    assertEquals(1,jdbc.queryForObject("""
        SELECT COUNT(*) FROM workspaces w JOIN selection_offers o ON o.id=w.source_offer_id
        JOIN applications a ON a.id=o.application_id WHERE w.id=? AND w.phase='NEGOTIATING'
        AND w.closed_at IS NULL AND w.state_epoch=1 AND o.released_at IS NULL AND a.status='ACCEPTED'
        """,Integer.class,id));
    assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM notifications WHERE event_key=?",Integer.class,"NEGOTIATION_CLOSED:"+id));
    jdbc.update("UPDATE postings SET status='MATCHED' WHERE id=?",posting);
    var result=c.owner().call("POST",path,command,k,true);
    ok(result);
    assertEquals("PAUSED",data(result).path("postingStatus").asText());
 }

 @Test void confirmedVersionsKeepOriginalTermsAndBothDecisions() throws Exception {
    var a=active();
    var first=a.agreement();
    var owner=a.flow().c().owner();
    var developer=a.flow().c().developer();
    var base=space(a.flow().offer());
    var pending=sendChange(a,changeDraft(a,request(a),200000,3));
    var before=data(owner.call("GET",base+"/versions",null,null,false));
    assertEquals(1,before.path("items").size(),before.toString());
    assertEquals(first.path("revisionId"),before.path("currentRevisionId"));
    error(owner.call("GET",base+"/agreement?versionNo=2",null,null,false),404,"RESOURCE_NOT_FOUND");
    approve(a,pending);
    var latest=current(a).agreement();
    assertEquals(2,latest.path("versionNo").asInt());
    var page=data(owner.call("GET",base+"/versions?limit=1",null,null,false));
    assertEquals(latest.path("revisionId"),page.path("currentRevisionId"));
    assertEquals(1,page.path("items").size());
    assertEquals(latest.path("snapshotHash"),page.at("/items/0/snapshotHash"));
    assertEquals(latest.at("/contract/amountWon").asLong(),page.at("/items/0/amountWon").asLong());
    assertEquals(latest.at("/contract/durationDays"),page.at("/items/0/durationDays"));
    assertEquals("2",page.path("nextCursor").asText());
    var second=data(developer.call("GET",base+"/versions?cursor=2&limit=1",null,null,false));
    assertEquals(before.path("items"),second.path("items"));
    assertTrue(second.path("nextCursor").isNull());
    assertEquals(latest.path("revisionId"),second.path("currentRevisionId"));
    for(var b:List.of(owner,developer)){
        assertEquals(first,data(b.call("GET",base+"/agreement?versionNo=1",null,null,false)));
        assertEquals(latest,data(b.call("GET",base+"/agreement?versionNo=2",null,null,false)));
        assertEquals(latest,data(b.call("GET",base+"/agreement",null,null,false)));
    }
    assertEquals(2,first.path("decisions").size());
    assertNotEquals(first.path("snapshotHash"),latest.path("snapshotHash"));
 }

 @Test void confirmedVersionsHideCandidatesAndForeignWorkspaces() throws Exception {
    publicRoute=true;
    var f=complete(flow());
    var owner=f.c().owner();
    var base=space(f.offer());
    var pending=submit(f,proposal(f));
    var page=data(owner.call("GET",base+"/versions",null,null,false));
    assertTrue(page.path("items").isArray() && page.path("items").isEmpty());
    assertTrue(page.path("currentRevisionId").isNull());
    error(owner.call("GET",base+"/agreement?versionNo=1",null,null,false),404,"RESOURCE_NOT_FOUND");
    ok(f.c().developer().call("POST",pp(pending)+"/accept",decision(pending),key(),true));
    var stranger=member();
    for(var path:List.of("/versions","/agreement?versionNo=1"))
        error(stranger.call("GET",base+path,null,null,false),404,"RESOURCE_NOT_FOUND");
    for(var path:List.of("/versions?limit=51","/versions?cursor=0","/agreement?versionNo=0"))
        error(owner.call("GET",base+path,null,null,false),400,"VALIDATION_FAILED");
    assertEquals(1,data(owner.call("GET",base+"/versions",null,null,false)).at("/items/0/versionNo").asInt());
 }

 @Test void partialRecheckReleasesOnlyObsoleteHelpGroups() throws Exception {
    var a=active();
    var owner=a.flow().c().owner();
    var dev=a.flow().c().developer();
    var i=reviewing(a);
    String path=ip(i);
    String first=i.at("/criteria/0/criterionId").asText();
    String second=i.at("/criteria/1/criterionId").asText();
    assertFalse(second.isBlank());
    var save=owner.call("POST",path+"/observations",Map.of(
        "expectedVersion",i.path("rowVersion").asLong(),"expectedEpoch",i.path("stateEpoch").asLong(),
        "observations",List.of(
            Map.of("criterionId",first,"result","BLOCKED","actualResult","메뉴를 찾을 수 없어요.","evidenceArtifactIds",List.of()),
            Map.of("criterionId",second,"result","EVIDENCE_PENDING","actualResult","운영 화면 설명 필요","evidenceArtifactIds",List.of()))),key(),true);
    ok(save);
    var blocked=data(save);
    var body=Map.of("expectedVersion",blocked.path("rowVersion").asLong(),"expectedEpoch",blocked.path("stateEpoch").asLong(),
            "criterionIds",List.of(first,second));
    String command=key();
    var submitted=owner.call("POST",path+"/help-requests",body,command,true);
    assertEquals(201,submitted.statusCode(),submitted.body());
    var help=data(submitted);
    assertEquals(help,data(owner.call("POST",path+"/help-requests",body,command,true)));
    String old="/inspection-help/"+help.path("helpRequestId").asText();
    error(member().call("GET",old,null,null,false),404,"RESOURCE_NOT_FOUND");
    error(owner.call("POST",path+"/help-requests",Map.of("expectedVersion",help.path("inspectionVersion").asLong(),
          "expectedEpoch",help.path("stateEpoch").asLong(),"criterionIds",List.of(second)),key(),true),409,"STATE_CONFLICT");
    var recheck=owner.call("POST",path+"/observations",Map.of(
        "expectedVersion",help.path("inspectionVersion").asLong(),"expectedEpoch",help.path("stateEpoch").asLong(),
        "observations",List.of(Map.of("criterionId",first,"result","PASS","actualResult","메뉴 확인 완료",
        "evidenceArtifactIds",List.of(i.at("/delivery/artifacts/0/artifactId").asText())))),key(),true);
    ok(recheck);
    var after=data(recheck);
    assertFalse(data(dev.call("GET",old,null,null,false)).path("basisCurrent").asBoolean());
    var retry=owner.call("POST",path+"/help-requests",Map.of("expectedVersion",after.path("rowVersion").asLong(),
          "expectedEpoch",after.path("stateEpoch").asLong(),"criterionIds",List.of(second)),key(),true);
    assertEquals(201,retry.statusCode(),retry.body());
    var current=data(retry);
    assertTrue(current.path("basisCurrent").asBoolean());
    var response=Map.of("expectedVersion",current.path("rowVersion").asLong(),
          "expectedInspectionVersion",current.path("inspectionVersion").asLong(),"expectedEpoch",current.path("stateEpoch").asLong(),
          "instructions","운영 메뉴를 여세요.","evidenceText","메뉴 화면에 승인 내역이 표시됩니다.");
    error(dev.call("POST",old+"/responses",response,key(),true),409,"STALE_REVISION");
    var answered=dev.call("POST","/inspection-help/"+current.path("helpRequestId").asText()+"/responses",response,key(),true);
    ok(answered);
    var result=data(owner.call("GET",path,null,null,false));
    assertEquals(2,result.path("helpRequestIds").size());
    assertEquals("PASS",result.at("/criteria/0/result").asText());
    assertEquals("EVIDENCE_PENDING",result.at("/criteria/1/result").asText());
    assertEquals("OPEN",result.path("status").asText());
 }

 private JsonNode history(Browser viewer, Flow flow, String query) throws Exception {
    var response=viewer.call("GET",space(flow.offer())+"/history"+query,null,null,false);
    ok(response);
    return data(response);
 }

 @Test void developerProgressCanBeSharedAndReadOnlyByProjectParticipants() throws Exception {
    var a=active();
    var f=a.flow();
    var developer=f.c().developer();
    var owner=f.c().owner();
    var outsider=member();
    String workspace=space(f.offer());
    String path=workspace+"/progress";
    String revision=a.agreement().path("revisionId").asText();
    var body=Map.of("expectedRevisionId",revision,"note","첫 번째 화면 구현을 완료했습니다.\n합성 진행 공유");
    error(owner.call("POST",path,body,key(),true),403,"ACTION_NOT_ALLOWED");
    error(outsider.call("POST",path,body,key(),true),404,"RESOURCE_NOT_FOUND");
    error(developer.call("POST",path,Map.of("expectedRevisionId",revision,"note"," "),key(),true),400,"VALIDATION_FAILED");
    error(developer.call("POST",path,Map.of("expectedRevisionId",revision,"note","가".repeat(2001)),key(),true),400,"VALIDATION_FAILED");
    String command=key();
    var response=developer.call("POST",path,body,command,true);
    assertEquals(201,response.statusCode(),response.body());
    var shared=data(response);
    var retry=developer.call("POST",path,body,command,true);
    assertEquals(201,retry.statusCode(),retry.body());
    assertEquals(shared,data(retry));
    error(developer.call("POST",path,Map.of("expectedRevisionId",revision,"note","다른 내용"),command,true),409,"IDEMPOTENCY_CONFLICT");
    assertEquals(a.epoch(),current(a).epoch());
    var page=history(owner,f,"?limit=1");
    var item=page.path("items").get(0);
    assertEquals("PROGRESS_SHARED",item.path("kind").asText());
    assertEquals(shared.path("eventId"),item.path("eventId"));
    assertEquals(body.get("note"),item.path("note").asText());
    assertEquals(1,item.path("sequenceNo").asInt());
    assertEquals(page,history(developer,f,"?limit=1"));
    assertFalse(history(owner,f,"?limit=1&cursor="+page.path("nextCursor").asText()).path("items").get(0).path("eventId").equals(item.path("eventId")));
    error(outsider.call("GET",workspace+"/history",null,null,false),404,"RESOURCE_NOT_FOUND");
    long count=jdbc.queryForObject("SELECT COUNT(*) FROM audit_events WHERE workspace_id=? AND event_type='PROJECT_PROGRESS_SHARED'",
            Long.class,f.offer().path("workspaceId").asLong());
    assertEquals(1,count);
 }

 @Test void progressUsesTheCurrentContractAndPreservesEarlierSharedHistory() throws Exception {
    var a=active();
    var f=a.flow();
    var developer=f.c().developer();
    String workspace=space(f.offer());
    String path=workspace+"/progress";
    String revision=a.agreement().path("revisionId").asText();
    var first=Map.of("expectedRevisionId",revision,"note","계약 1차 진행 내용");
    assertEquals(201,developer.call("POST",path,first,key(),true).statusCode());
    approve(a,sendChange(a,changeDraft(a,request(a),200000,3)));
    var changed=current(a);
    error(developer.call("POST",path,first,key(),true),409,"STALE_REVISION");
    var second=Map.of("expectedRevisionId",changed.agreement().path("revisionId").asText(),"note","계약 2차 진행 내용");
    ok(developer.call("PUT",workspace+"/my-archive",Map.of("archived",true),null,true));
    error(developer.call("POST",path,second,key(),true),409,"STATE_CONFLICT");
    ok(developer.call("PUT",workspace+"/my-archive",Map.of("archived",false),null,true));
    assertEquals(201,developer.call("POST",path,second,key(),true).statusCode());
    reviewing(changed);
    error(developer.call("POST",path,second,key(),true),409,"STATE_CONFLICT");
    var notes=history(f.c().owner(),f,"?limit=50").path("items").valueStream()
            .filter(e->e.path("kind").asText().equals("PROGRESS_SHARED")).toList();
    assertEquals(List.of("계약 2차 진행 내용","계약 1차 진행 내용"),notes.stream().map(e->e.path("note").asText()).toList());
    assertEquals(List.of(2,1),notes.stream().map(e->e.path("sequenceNo").asInt()).toList());
 }

 @Test void historyPagesCoverConfirmedChangesThroughCompletion() throws Exception {
    var r=ready(true);
    var f=r.a().flow();
    var s=pay(r,open(r),3210000,null);
    s=received(r,s,"DISPUTE","합성 비공개 이의 사유");
    s=pay(r,s,3210000,s.path("payments").get(0).path("paymentRecordId").asText());
    closed(r,settled(r,received(r,s,"CONFIRM",null)));
    var full=history(f.c().owner(),f,"?limit=50");
    var expected=full.path("items").valueStream().toList();
    assertTrue(full.path("nextCursor").isNull());
    var kinds=expected.stream().map(e->e.path("kind").asText()).toList();
    assertEquals("PROJECT_COMPLETED",kinds.getFirst());
    assertEquals("WORKSPACE_OPENED",kinds.getLast());
    assertEquals(List.of("PROJECT_COMPLETED","SETTLEMENT_COMPLETED","RECEIPT_CONFIRMED","PAYMENT_CORRECTED",
        "RECEIPT_DISPUTED","PAYMENT_RECORDED","SETTLEMENT_STARTED","INSPECTION_ACCEPTED","INSPECTION_STARTED",
        "REDELIVERED","CORRECTION_REQUESTED","INSPECTION_STARTED","DELIVERED","CHANGE_CONFIRMED",
        "CHANGE_PROPOSED","REQUEST_CREATED","CONTRACT_CONFIRMED","CONTRACT_PROPOSED","WORKSPACE_OPENED"),
        kinds.stream().filter(k->!k.equals("ACCESS_CONFIRMED")).toList());
    assertEquals(2,expected.get(kinds.indexOf("CHANGE_CONFIRMED")).path("sequenceNo").asInt());
    assertTrue(expected.get(kinds.indexOf("CHANGE_CONFIRMED")).path("inspectionId").isNull());
    var accepted = expected.get(kinds.indexOf("INSPECTION_ACCEPTED"));
    var correction = expected.get(kinds.indexOf("CORRECTION_REQUESTED"));
    assertEquals(r.inspection().path("inspectionId"),accepted.path("inspectionId"));
    assertNotEquals(accepted.path("inspectionId"),correction.path("inspectionId"));
    var response = f.c().developer().call("GET","/inspections/"+correction.path("inspectionId").asText(),null,null,false);
    ok(response);
    var previousInspection = data(response);
    assertEquals("CHANGES_REQUESTED",previousInspection.path("status").asText());
    assertEquals(correction.path("sequenceNo"),previousInspection.path("attemptNo"));
    for (var event:expected) {
        if (event.path("kind").asText().equals("INSPECTION_STARTED")) {
            var decision = event.path("sequenceNo").equals(accepted.path("sequenceNo")) ? accepted : correction;
            assertEquals(decision.path("inspectionId"),event.path("inspectionId"));
        }
    }
    assertFalse(full.toString().contains("비공개"));
    assertFalse(full.toString().contains("실제 송금"));
    var paged=new ArrayList<JsonNode>();
    String query="?limit=3";
    while(true) {
        var page=history(f.c().developer(),f,query);
        paged.addAll(page.path("items").valueStream().toList());
        if(page.path("nextCursor").isNull()) break;
        assertTrue(paged.size()<expected.size());
        query="?limit=3&cursor="+page.path("nextCursor").asText();
    }
    assertEquals(expected,paged);
    assertEquals(expected.size(),paged.stream().map(e->e.path("eventId").asText()).distinct().count());
    for(int i=1;i<paged.size();i++) {
        var previous=java.time.Instant.parse(paged.get(i-1).path("occurredAt").asText());
        assertFalse(java.time.Instant.parse(paged.get(i).path("occurredAt").asText()).isAfter(previous));
    }
 }

 @Test void historyHidesDraftsAndRejectsForeignAccessAndCursors() throws Exception {
    publicRoute=true;
    var a=active();
    var f=a.flow();
    var owner=f.c().owner();
    var path=space(f.offer())+"/history";
    var before=history(owner,f,"");
    var draft=delivery(a,null,List.of());
    assertEquals(before,history(owner,f,""));
    assertEquals(before,history(f.c().developer(),f,""));
    error(member().call("GET",path,null,null,false),404,"RESOURCE_NOT_FOUND");
    for(String suffix:List.of("?limit=0","?limit=51","?cursor=bogus"))
        error(owner.call("GET",path+suffix,null,null,false),400,"VALIDATION_FAILED");
    var other=active().flow();
    var foreign=history(other.c().owner(),other,"?limit=1").path("nextCursor").asText();
    error(owner.call("GET",path+"?cursor="+foreign,null,null,false),400,"VALIDATION_FAILED");
    var i=observe(a,review(a,submitDelivery(a,draft)),"BLOCKED");
    help(a,i);
    assertEquals("HELP_REQUESTED",history(owner,f,"").path("items").get(0).path("kind").asText());
 }

 @Test void historyRequiresMembershipEvenAfterAnEarlierRead() throws Exception {
    var f=flow();
    var owner=f.c().owner();
    var id=f.offer().path("workspaceId").asLong();
    var page=history(owner,f,"");
    jdbc.update("UPDATE workspace_members SET archived_at=UTC_TIMESTAMP(6) WHERE workspace_id=? AND member_id=?",id,owner.id);
    assertEquals(page,history(owner,f,""));
    jdbc.update("DELETE FROM workspace_members WHERE workspace_id=? AND member_id=?",id,owner.id);
    error(owner.call("GET",space(f.offer())+"/history",null,null,false),404,"RESOURCE_NOT_FOUND");
 }

 @Test void historyShowsClosedNegotiationWithoutReasonOrUnsentCandidate() throws Exception {
    var f=complete(flow());
    proposal(f);
    var owner=f.c().owner();
    assertEquals(1,history(owner,f,"").path("items").size());
    ok(owner.call("POST",space(f.offer())+"/negotiation-close",Map.of("reason","합성 예산 재검토"),key(),true));
    var page=history(f.c().developer(),f,"");
    assertEquals(List.of("NEGOTIATION_CLOSED","WORKSPACE_OPENED"),
        page.path("items").valueStream().map(e->e.path("kind").asText()).toList());
    assertFalse(page.toString().contains("재검토"));
 }


 @Test
 @EnabledIfEnvironmentVariable(named="RUN_FEEDBACK_INTEGRATION", matches="true")
 void directInvitationFeedbackRequiresProjectCompletion() throws Exception {
    var r=ready(false);
    var f=r.a().flow();
    String path=space(f.offer())+"/feedback";
    var payment=pay(r,open(r),3210000,null);
    var settlement=settled(r,received(r,payment,"CONFIRM",null));
    var input=Map.of("confirmProfileSharing",true,"body","수정 내역을 잘 설명해 주셨어요.","tags",List.of());
    error(f.c().owner().call("POST",path,input,key(),true),404,"RESOURCE_NOT_FOUND");
    closed(r,settlement);
    ok(f.c().owner().call("POST",path,input,key(),true));
    var reply=f.c().developer().call("POST",path,Map.of("confirmProfileSharing",true,"body","요청이 명확했어요.","tags",List.of("CLEAR")),key(),true);
    ok(reply);
    assertEquals(input.get("body"),data(reply).path("received").path("body").asText());
    assertEquals(0,data(reply).path("received").path("tags").size());
 }
}
