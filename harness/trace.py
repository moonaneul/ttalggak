"""Build the 52-row requirement index from the team's existing v19/v3 sources."""
import argparse
import json
import re
from pathlib import Path
from common import ROOT, digest, git, read_json, write_json

REQ = 'project/docs/planning-v2/requirements/요구사항명세서.json'
LINKS = 'project/docs/service-design-v3/요구사항_DB_API_추적표.json'
OPENAPI = 'project/docs/service-design-v3/API/openapi.json'
BASE = 'project/backend-java/src/main/java/com/ssafy/scope/'
TEST = 'project/backend-java/src/test/java/com/ssafy/scope/'
PY = 'project/ai-service/'
UI = 'project/frontend-vue/'
EXTRA = {
    'FR-12': ([BASE+'agreement/ChangeService.java', BASE+'agreement/ChangeMapper.java',
               UI+'src/team/TeamChange.vue', UI+'src/team/WorkRequestWorkflow.vue'],
              [TEST+'agreement/WorkRequestWorkflowTest.java', TEST+'agreement/DashboardHttpIntegrationTest.java']),
    'FR-14': ([BASE+'agreement/ChangeService.java', BASE+'agreement/ChangeMapper.java', BASE+'agreement/ChangeDtos.java',
               BASE+'workspace/DashboardMapper.java', BASE+'workspace/DashboardService.java',
               UI+'src/team/change-api.ts', UI+'src/team/RevisionPanel.vue', UI+'src/team/WorkRequestWorkflow.vue'],
              [TEST+'agreement/WorkRequestWorkflowTest.java', TEST+'agreement/DashboardHttpIntegrationTest.java',
               UI+'tests/correction-workflow.mjs']),
    'FR-16': ([BASE+'agreement/DeliveryService.java', BASE+'agreement/DeliveryMapper.java',
               UI+'src/team/DeliveryPanel.vue', UI+'src/team/DeliveryCheckDetails.vue', UI+'src/team/ManualInspection.vue'],
              [TEST+'agreement/InspectionReadinessTest.java', TEST+'agreement/DeliveryHttpIntegrationTest.java']),
    'FR-17': ([BASE+'agreement/DeliveryService.java', BASE+'workspace/DashboardMapper.java', UI+'src/team/DeliveryPanel.vue'],
              [TEST+'agreement/InspectionReadinessTest.java', TEST+'agreement/DeliveryHttpIntegrationTest.java']),
    'FR-19': ([BASE+'agreement/InspectionService.java', BASE+'agreement/DeliveryService.java', UI+'src/team/ManualInspection.vue'],
              [TEST+'agreement/InspectionReadinessTest.java', TEST+'agreement/DeliveryHttpIntegrationTest.java']),
    'FR-20': ([BASE+'agreement/SettlementService.java', BASE+'agreement/SettlementMapper.java',
               BASE+'agreement/EarlyClosureService.java', BASE+'agreement/EarlyClosureMapper.java',
               UI+'src/team/SettlementPanel.vue', UI+'src/team/EarlyClosurePanel.vue', UI+'src/team/early-closure-api.ts'],
              [TEST+'agreement/EarlyClosureServiceTest.java', TEST+'agreement/SettlementHttpIntegrationTest.java',
               UI+'tests/unified-session.mjs']),
    'FR-15': ([BASE+'document/DocumentService.java', BASE+'document/DocumentMapper.java',
               BASE+'document/DocumentStorage.java', BASE+'document/DocumentFormat.java',
               UI+'src/team/DocumentPanel.vue', UI+'src/team/document-api.ts'],
              [TEST+'agreement/DocumentHttpIntegrationTest.java', UI+'tests/unified-session.mjs']),
    'FR-34': ([BASE+'agreement/InspectionService.java', UI+'src/team/ManualInspection.vue',
               UI+'src/team/InspectionHelpPanel.vue', UI+'src/team/change-api.ts'],
              [TEST+'agreement/DashboardHttpIntegrationTest.java', UI+'tests/unified-session.mjs']),
    'FR-11': ([BASE+'agreement/AgreementService.java', BASE+'agreement/AgreementMapper.java',
               BASE+'workspace/WorkspaceController.java', BASE+'workspace/WorkspaceHistoryService.java',
               BASE+'workspace/WorkspaceHistoryMapper.java', UI+'src/team/WorkspaceHistory.vue',
               UI+'src/team/policy-api.ts', UI+'src/team/pages/HomePage.vue', UI+'src/team/TeamChange.vue',
               UI+'src/team/AgreementVersions.vue', UI+'src/team/ContractPreview.vue'],
              [TEST+'agreement/DashboardHttpIntegrationTest.java', UI+'tests/unified-session.mjs']),
    'FR-08': ([BASE+'agreement/NegotiationService.java', BASE+'agreement/NegotiationMapper.java',
               BASE+'workspace/WorkspaceProgressService.java', BASE+'workspace/WorkspaceHistoryService.java',
               BASE+'workspace/WorkspaceHistoryMapper.java', UI+'src/team/WorkspaceHistory.vue',
               UI+'src/team/NegotiationClose.vue', UI+'src/team/InitialContract.vue',
               UI+'src/team/pages/HomePage.vue'], [TEST+'agreement/DashboardHttpIntegrationTest.java']),
    'FR-31': ([BASE+'workspace/DashboardService.java', BASE+'workspace/DashboardMapper.java',
               BASE+'notification/NotificationService.java', UI+'src/team/pages/HomePage.vue',
               UI+'src/team/pages/NotificationsPage.vue'], [TEST+'agreement/DashboardHttpIntegrationTest.java']),
    'FR-01': ([BASE+'auth/SocialSignupController.java', BASE+'auth/SocialSignupService.java', BASE+'auth/SocialOAuth.java', BASE+'auth/MemberSession.java'], [TEST+'auth/SocialSignupDatabaseTest.java', TEST+'auth/SocialOAuthEntryTest.java', TEST+'auth/SocialSignupServiceTest.java', TEST+'auth/SocialTokenResponseTest.java']),
    'FR-22': ([PY+'app/change_v3.py', UI+'src/team/TeamChange.vue', UI+'src/team/change-api.ts'], [PY+'tests/test_change_v3.py', TEST+'agreement/ChangeHttpIntegrationTest.java', UI+'tests/change-live.mjs']),
    'FR-30': ([PY+'app/review_v3.py', UI+'src/team/ReviewPanel.vue', UI+'src/team/change-api.ts'], [PY+'tests/test_phase2.py', TEST+'agreement/DeliveryHttpIntegrationTest.java', UI+'tests/change-live.mjs']),
    'FR-26': (['project/ai-preview/followup.py', 'project/ai-preview/pdf_ingestion.py'], ['project/ai-preview/verify_followup.py']),
    'FR-27': (
        ['project/ai-preview/intake.py', BASE+'consultation/ConsultationController.java',
         PY+'app/consult_v3.py', UI+'src/team/ConsultPanel.vue'],
        ['project/ai-preview/verify_followup.py', TEST+'consultation/ConsultationHttpIntegrationTest.java',
         TEST+'consultation/ConsultationChromeIntegrationTest.java', UI+'tests/consult-live.mjs',
         PY+'tests/test_consult_v3.py'],
    ),
    'FR-28': (
        ['project/ai-preview/semantic_recommendation.py', BASE+'matching/MatchingController.java',
         BASE+'profile/ProfileController.java', PY+'app/recommend_v3.py', UI+'src/team/RecommendationPanel.vue'],
        ['project/ai-preview/verify_followup.py', TEST+'matching/MatchingHttpIntegrationTest.java',
         TEST+'matching/RecommendationChromeIntegrationTest.java', PY+'tests/test_recommend_v3.py',
         UI+'tests/recommend-live.mjs'],
    ),
    'FR-29': ([BASE+'review/ReviewController.java'], [TEST+'review/ReviewHttpIntegrationTest.java']),
    'FR-32': ([BASE+'report/ReportService.java', BASE+'report/ReportMapper.java', BASE+'auth/AccessPolicy.java',
               BASE+'agreement/FeedbackService.java', BASE+'agreement/ProfileFeedbackService.java',
               BASE+'agreement/FeedbackMapper.java', UI+'src/team/FeedbackReport.vue',
               BASE+'report/RestrictionService.java', BASE+'report/RestrictionMapper.java',
               BASE+'agreement/DeliveryAccess.java', BASE+'agreement/NegotiationMapper.java', BASE+'workspace/DashboardService.java',
               UI+'src/team/PostingReport.vue', UI+'src/team/pages/AdminReportsPage.vue', UI+'src/team/report-api.ts',
               UI+'src/team/pages/AdminRestrictionsPage.vue', UI+'src/team/restriction-api.ts'],
              [TEST+'report/ReportServiceTest.java', TEST+'report/RestrictionServiceTest.java', TEST+'auth/AccessPolicyTest.java',
               TEST+'agreement/ExistingTradeAccessTest.java', TEST+'agreement/DashboardHttpIntegrationTest.java',
               UI+'tests/unified-session.mjs']),
    'FR-33': ([BASE+'reference/ReferenceProjectService.java', BASE+'reference/ReferenceProjectMapper.java',
               UI+'src/team/pages/ReferenceProjectsPage.vue', UI+'src/team/reference-api.ts'],
              [TEST+'reference/ReferenceProjectServiceTest.java', UI+'tests/unified-session.mjs']),
    'FR-23': ([BASE+'auth/AuthController.java', BASE+'profile/ProfileController.java'], [TEST+'auth/AuthHttpIntegrationTest.java', TEST+'profile/ProfileHttpIntegrationTest.java']),
    'NFR-01': ([BASE+'auth/AccessPolicy.java'], [TEST+'auth/AccessPolicyTest.java']),
    'NFR-02': ([BASE+'agreement/ChangeWorker.java', BASE+'agreement/ReviewGuideWorker.java'], [TEST+'agreement/ChangeHttpIntegrationTest.java', TEST+'agreement/DeliveryHttpIntegrationTest.java']),
    'NFR-04': ([BASE+'common/ApiResponse.java', BASE+'common/ApiExceptionHandler.java'], [TEST+'auth/AuthHttpIntegrationTest.java']),
    'NFR-05': ([PY+'app/change_v3.py', PY+'app/review_v3.py', BASE+'agreement/ChangeWorker.java'], [PY+'tests/test_contract_boundary.py', TEST+'agreement/ChangeHttpIntegrationTest.java', TEST+'agreement/DeliveryHttpIntegrationTest.java']),
    'NFR-07': (['project/scripts/verify_java_change.py', 'harness/main.py'], ['harness/test_harness.py']),
    'NFR-08': (['project/scripts/verify_java_change.py'], [UI+'tests/restaurant-demo.mjs', TEST+'agreement/ChangeHttpIntegrationTest.java']),
    'NFR-06': (['project/ai-preview/pdf_ingestion.py', 'project/ai-preview/pdf_layout.py'], []),
    'NFR-09': ([BASE+'workspace/DashboardController.java', BASE+'posting/PostingController.java'], [TEST+'agreement/DashboardHttpIntegrationTest.java', TEST+'posting/PostingHttpIntegrationTest.java']),
    'NFR-10': ([BASE+'auth/RegistrationPolicy.java', 'project/backend-java/src/main/resources/policies/privacy-dev.txt'], []),
    'DR-01': (['project/ai-preview/pipeline.py'], ['project/ai-preview/verify_followup.py']),
    'DR-03': (['project/ai-preview/README.md', 'project/scripts/evaluate_phase2.py'], []),
    'DR-07': (['project/scripts/prepare_v3_db.py'], [TEST+'MySqlFixtureIntegrationTest.java']),
}
TEST_BY_CONTROLLER = {'AuthController':'auth/AuthHttpIntegrationTest.java', 'CsrfController':'auth/AuthHttpIntegrationTest.java',
    'ProfileController':'profile/ProfileHttpIntegrationTest.java', 'DraftController':'draft/DraftHttpIntegrationTest.java',
    'ConsultationController':'consultation/ConsultationHttpIntegrationTest.java', 'PostingController':'posting/PostingHttpIntegrationTest.java',
    'MatchingController':'matching/MatchingHttpIntegrationTest.java', 'LifecycleController':'matching/LifecycleHttpIntegrationTest.java',
    'AgreementController':'agreement/AgreementHttpIntegrationTest.java', 'ContractDraftController':'agreement/ContractDraftHttpIntegrationTest.java',
    'DocumentController':'agreement/DocumentHttpIntegrationTest.java',
    'ChangeController':'agreement/ChangeHttpIntegrationTest.java', 'DeliveryController':'agreement/DeliveryHttpIntegrationTest.java',
    'DirectInvitationController':'agreement/DirectInvitationHttpIntegrationTest.java', 'SettlementController':'agreement/SettlementHttpIntegrationTest.java',
    'ReviewController':'review/ReviewHttpIntegrationTest.java', 'DashboardController':'agreement/DashboardHttpIntegrationTest.java',
    'NotificationController':'matching/LifecycleHttpIntegrationTest.java',
    'SocialLinkController':'auth/SocialLinkTest.java',
    'NegotiationController':'agreement/DashboardHttpIntegrationTest.java',
    'WorkspaceController':'auth/AuthHttpIntegrationTest.java',
    'ReferenceProjectController':'reference/ReferenceProjectHttpIntegrationTest.java',
    'RestrictionController':'report/RestrictionServiceTest.java',
    'EarlyClosureController':'agreement/SettlementHttpIntegrationTest.java'}
RUNTIME_CANDIDATES = {
    'FR-15':[('GET','/api/v1/drafts/{draftId}/documents')],
    'FR-01':[('GET','/api/v1/social/status'),('POST','/api/v1/social/signup'),('POST','/api/v1/social/cancel'),
              ('GET','/api/v1/social/links'),('POST','/api/v1/social/links/start'),
              ('POST','/api/v1/social/links'),('DELETE','/api/v1/social/links/pending')],
    'FR-31':[('POST','/api/v1/notifications/{id}/read')],
    'FR-09':[('GET','/api/v1/workspaces/{workspaceId}/revisions/latest-initial')],
    'FR-12':[('POST','/api/v1/workspaces/{workspaceId}/work-requests'),('GET','/api/v1/workspaces/{workspaceId}/work-requests'),('GET','/api/v1/work-requests/{requestId}'),('PATCH','/api/v1/work-requests/{requestId}')],
    'FR-22':[('POST','/api/v1/work-requests/{requestId}/analyses'),('GET','/api/v1/work-requests/{requestId}/analyses')],
    'FR-24':[('POST','/api/v1/applications/{applicationId}/clarifications'),('GET','/api/v1/applications/{applicationId}/clarifications')],
    'FR-29':[('POST','/api/v1/applications/{applicationId}/analyses'),('GET','/api/v1/applications/{applicationId}/analyses')],
    'FR-30':[('POST','/api/v1/inspections/{inspectionId}/guides'),('GET','/api/v1/inspections/{inspectionId}/guides')],
}


def norm(path):
    return re.sub(r'\{[^}]+\}', '{}', path.rstrip('/'))


def controllers(repo):
    routes = {}
    for file in sorted((repo/BASE).rglob('*Controller.java')):
        rel = file.relative_to(repo).as_posix()
        content = file.read_text(encoding='utf-8')
        prefix = re.search(r'@RequestMapping\(\s*(?:value\s*=\s*)?"([^"]+)"', content)
        prefix = prefix[1] if prefix else ''
        for method, path in re.findall(r'@(Get|Post|Patch|Put|Delete)Mapping(?:\(\s*(?:value\s*=\s*)?"([^"]+)"[^)]*\)|(?=\s))', content):
            routes.setdefault((method.upper(), norm(prefix+path)), []).append(rel)
    return routes


def ddl(repo):
    db = repo/'project/docs/service-design-v3/DB'
    sql = [(p, p.read_text(encoding='utf-8')) for p in sorted(db.glob('*.sql')) if not p.name.startswith('02_')]
    table_map = {}
    for p, content in sql:
        for name in re.findall(r'\bCREATE TABLE\s+(?:IF NOT EXISTS\s+)?`?(\w+)`?', content, flags=re.I):
            table_map.setdefault(name.lower(), []).append(p.relative_to(repo).as_posix())
    return table_map


def validate(repo=ROOT):
    repo = Path(repo)
    raw = read_json(repo/REQ)
    links = read_json(repo/LINKS)
    review_path = 'specs/sdd3-review-index.json'
    review = read_json(repo/review_path)
    reference = read_json(repo/'specs/reference-index.json')
    requirements = raw['requirements']
    req_ids = [r['id'] for r in requirements]
    link_map = {x['requirement_id']: x for x in links}
    errors, findings, rows = [], [], []
    expected = {f'{prefix}-{i:02d}' for prefix, count in [('FR',35),('NFR',10),('DR',7)] for i in range(1,count+1)}
    if len(req_ids) != len(set(req_ids)) or set(req_ids) != expected:
        errors.append('requirement IDs missing/duplicate')
    if len(links) != len(link_map) or set(link_map) != expected:
        errors.append('v3 trace IDs missing/duplicate')
    paths = read_json(repo/OPENAPI)['paths']
    api = {(method.upper(), norm(path)) for path, operations in paths.items() for method in operations if method in {'get','post','patch','delete','put','head','options'}}
    route_map = controllers(repo)
    tables = ddl(repo)
    seen_ac = set()
    for req in requirements:
        ident = req['id']
        link = link_map.get(ident, {})
        ac = req.get('acceptance_criteria', [])
        ac_ids = [item['id'] for item in ac]
        if not ac_ids or len(set(ac_ids)) != len(ac_ids) or seen_ac.intersection(ac_ids) or any(not x.get('expected') for x in ac):
            errors.append(ident+': missing/duplicate AC')
        seen_ac.update(ac_ids)
        screens = sorted(set(req.get('screens', []) + link.get('screens', [])))
        use_cases = link.get('use_cases', [])
        for screen in screens:
            if screen not in reference['screens']:
                errors.append(ident+': unknown screen '+screen)
        for uc in use_cases:
            if uc not in reference['use_cases']:
                errors.append(ident+': unknown use case '+uc)
        impl, tests, operations = set(), set(), []
        for item in link.get('apis', []):
            method, path = item['method'], item['path']
            key = (method.upper(), norm(path))
            matches = route_map.get(key, [])
            if key not in api:
                findings.append({'requirement':ident,'type':'API_NOT_IN_OPENAPI','ref':method+' '+path})
            elif not matches:
                findings.append({'requirement':ident,'type':'NO_STATIC_JAVA_ROUTE','ref':method+' '+path})
            impl.update(matches)
            for match in matches:
                name = TEST_BY_CONTROLLER.get(Path(match).stem)
                if name:
                    tests.add(TEST+name)
            operations.append({'method':method,'path':path,'contract_level':item.get('contract_level','UNKNOWN'),
                               'openapi':key in api,'java_controllers':matches})
        linked_tables = {}
        runtime_candidates=[]
        for method,path in RUNTIME_CANDIDATES.get(ident,[]):
            key=(method,norm(path));matches=route_map.get(key,[])
            runtime_candidates.append({'method':method,'path':path,'openapi':key in api,'java_controllers':matches,
                                       'note':'actual runtime route candidate; old planning path remains in source'})
            if not matches: errors.append(ident+': missing required current route '+path)
            impl.update(matches)
            for match in matches:
                test=TEST_BY_CONTROLLER.get(Path(match).stem)
                if test: tests.add(TEST+test)
        for table in link.get('tables', []):
            linked_tables[table] = tables.get(table.lower(), [])
            if not linked_tables[table]:
                findings.append({'requirement':ident,'type':'TABLE_NOT_IN_ACTIVE_DDL','ref':table})
        if ident=='FR-01':
            linked_tables['member_social_accounts']=tables.get('member_social_accounts',[])
            if not linked_tables['member_social_accounts']:
                errors.append('FR-01: missing social account delta table')
        extra_impl, extra_tests = EXTRA.get(ident, ([], []))
        impl.update(extra_impl); tests.update(extra_tests)
        missing = [path for path in sorted(impl|tests) if not (repo/path).is_file()]
        for path in missing:
            findings.append({'requirement':ident,'type':'MISSING_CODE_OR_TEST_LINK','ref':path})
        impl.difference_update(missing); tests.difference_update(missing)
        scope = 'INTEGRATED_EVIDENCE' if ident in {'FR-22','FR-30'} else 'INDEPENDENT_AI_VERIFIED' if ident in {'FR-26','FR-27','FR-28'} else 'CODE_CANDIDATES_NOT_AC_VERIFIED' if impl else 'UNVERIFIED_OR_PENDING'
        proof = 'specs/verification-20261211.json'
        tested = 'fb75f75'
        evidence = {'report':proof,'entry':'java-change-chrome.json','scope':'normal CHANGE integration only','tested_code_revision':tested} if ident=='FR-22' else {'report':proof,'entry':'java-review.json','scope':'initial and corrected delivery guide only','tested_code_revision':tested} if ident=='FR-30' else None
        if ident=='FR-01':
            scope = 'PARTIAL_SYNTHETIC_SOCIAL_VERIFIED'
            evidence = {'report':proof,'entry':'java-social.json','tested_code_revision':tested,'scope':'synthetic social signup transaction tests only; live provider OAuth and full FR-01 AC not verified'}
        ac_links=[]
        for item in ac:
            name=item['id']
            review_row=review['acceptance'].get(name)
            if not review_row:
                errors.append(name+': acceptance review missing')
                continue
            for test in review_row['tests']:
                file=repo/test['file']
                if not file.is_file() or not re.search(r'\b'+re.escape(test['method'])+r'\s*\(', file.read_text(encoding='utf-8')):
                    errors.append(name+': unknown reviewed method '+test['method'])
            ac_links.append({'id':name,'expected':item['expected'],'status_before_execution':review_row['if_unexecuted'],
                             'review':review_row,'test_candidates':sorted(tests)})
        if ident in {'FR-22','FR-30'}:
            for item in ac_links:
                if ident=='FR-22' and item['id'].endswith('02'):
                    item['evidence']={'report':proof,'entry':'java-races.json','tested_code_revision':tested,'scope':'version/consent/failure/timeout only'}
                else:
                    item['evidence']=evidence
        rows.append({'id':ident,'title':req['title'],'priority':req['team_priority'],'approval':req.get('status','UNKNOWN'),
                     'acceptance_ids':ac_ids,'use_cases':use_cases,'screens':screens,'apis':operations,'runtime_api_candidates':runtime_candidates,'tables':linked_tables,
                     'implementation_candidates':sorted(impl),'test_candidates':sorted(tests),'acceptance_trace':ac_links,'verification_scope':scope,'evidence':evidence})
    if set(review['acceptance']) != seen_ac:
        errors.append('acceptance review ID coverage differs from v19')
    recorded = {(a['requirement'], a['planned']): a for a in review['legacy_api']}
    current_gaps = {(a['requirement'], a['ref']) for a in findings if a['type']=='NO_STATIC_JAVA_ROUTE'}
    if current_gaps != set(recorded):
        errors.append('reviewed Java route gaps differ; compare and revise the review index')
    for key,item in recorded.items():
        if item['runtime']:
            method,path=item['runtime'].split(' ',1)
            if (method,norm(path)) not in route_map:
                errors.append(key[0]+': reviewed replacement route absent: '+item['runtime'])
    # The contract lock is checked separately from planned API matching.
    current = read_json(repo/'project/contracts/v3/CURRENT.json')
    lock = read_json(repo/'project/contracts/v3/contract-lock.json')
    if current['schema_version'] != lock['schema_version']:
        errors.append('CURRENT and lock versions differ')
    for path, checksum in lock['sha256'].items():
        if digest((repo/'project/contracts/v3'/path).read_bytes()) != checksum:
            errors.append('contract-lock mismatch: '+path)
    # Mapper SQL candidates are advisory: SQL parsing cannot establish runtime mapping correctness.
    sql_refs = set()
    for file in (repo/BASE).rglob('*Mapper.java'):
        content = re.sub(r'ON DUPLICATE KEY UPDATE', '', file.read_text(encoding='utf-8'), flags=re.I)
        for table in re.findall(r'\b(?:FROM|JOIN|INSERT INTO|UPDATE)\s+`?([a-z][a-z_0-9]+)`?', content, flags=re.I):
            if table.lower() not in tables and '_' in table:
                sql_refs.add((file.relative_to(repo).as_posix(), table.lower()))
    for file, table in sorted(sql_refs):
        findings.append({'type':'MAPPER_TABLE_CANDIDATE','ref':table,'path':file})
    critical={
        'project/frontend-vue/src/team/change-api.ts':['/work-requests/','/analyses','/inspections/','/guides'],
        'project/frontend-vue/src/team/TeamChange.vue':['FAILED'],
        'project/frontend-vue/src/team/ReviewPanel.vue':['FAILED'],
        BASE+'agreement/ChangeWorker.java':['502','504'],
        BASE+'agreement/ReviewGuideWorker.java':['502','504'],
        PY+'app/change_v3.py':['/internal/v3','analyses','analyze_review'],
        PY+'app/review_v3.py':['NOT_EXECUTED','NOT_DECIDED'],
        'project/contracts/v3/adapters/AiDtos.java':['record ChangeRequest','record ReviewRequest'],
        'project/contracts/v3/adapters/models.py':['CHANGE','REVIEW_GUIDE'],
    }
    for path, anchors in critical.items():
        if not (repo/path).is_file(): errors.append('missing integration anchor file '+path);continue
        content=(repo/path).read_text(encoding='utf-8')
        for anchor in anchors:
            if anchor not in content: errors.append('missing integration anchor '+path+' '+anchor)
    return {'schema_version':current['schema_version'],'peer_acknowledged':current.get('peer_acknowledged'),
            'source_files':{REQ:digest((repo/REQ).read_bytes()),LINKS:digest((repo/LINKS).read_bytes()),OPENAPI:digest((repo/OPENAPI).read_bytes()),review_path:digest((repo/review_path).read_bytes())},
            'requirements':rows,'summary':{'requirements':len(rows),'acceptance_ids':len(seen_ac),'use_cases':len(reference['use_cases']),
                'screens':len(reference['screens']),'api_operations':len(api),'static_java_routes':len(route_map),'tables':len(tables),
                'with_code_candidates':sum(bool(row['implementation_candidates']) for row in rows),'with_test_candidates':sum(bool(row['test_candidates']) for row in rows)},
            'errors':errors,'findings':findings}
