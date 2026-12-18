"""Disposable policy UI integration stack. Never connects to an existing database."""
from argparse import ArgumentParser
from contextlib import ExitStack
from pathlib import Path
import base64
import http.cookiejar
import json
import os
import secrets
import shutil
import signal
import socket
import subprocess
import tempfile
import time
from urllib.request import Request, build_opener, HTTPCookieProcessor


def port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def stop(process):
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGTERM)
        try: process.wait(timeout=12)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()


def wait(check, process, seconds=150):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if process.poll() is not None: raise RuntimeError('Owned test process exited; inspect its local log.')
        if check(): return
        time.sleep(.2)
    raise RuntimeError('Owned test process did not become ready.')


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--project', type=Path, default=Path(__file__).resolve().parents[1])
    cli.add_argument('--mysql-bin', type=Path, required=True)
    cli.add_argument('--maven', type=Path, required=True)
    cli.add_argument('--maven-cache', type=Path, required=True)
    cli.add_argument('--java-home', type=Path, required=True)
    cli.add_argument('--mode', choices=['jwt', 'cookie'], default='jwt')
    cli.add_argument('--access-seconds', type=int, default=15, help='Disposable test lifetime only; not an operating policy.')
    cli.add_argument('--skip-tests', action='store_true')
    cli.add_argument('--output', type=Path, required=True)
    args = cli.parse_args()
    project = args.project.resolve(strict=True)
    output = args.output.resolve(); output.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix='ddalkkak-policy-ui-', dir='/private/tmp'))
    copy = scratch / 'project'; copy.mkdir()
    shutil.copytree(project / 'backend-java', copy / 'backend-java', ignore=shutil.ignore_patterns('target'))
    data = scratch / 'data'; data.mkdir()
    mysql_port, java_port, vue_port = port(), port(), port()
    socket_file = scratch / 'mysql.sock'
    base = [str(args.mysql_bin / 'mysqld'), '--no-defaults', '--basedir=' + str(args.mysql_bin.parent), '--datadir=' + str(data), '--lower-case-table-names=2', '--log-error=' + str(output / 'mysql.log')]
    init = subprocess.run(base + ['--initialize-insecure'], capture_output=True, text=True)
    if init.returncode: raise RuntimeError('Disposable MySQL initialization failed; inspect mysql.log.')
    with ExitStack() as stack:
        db = subprocess.Popen(base + ['--bind-address=127.0.0.1', '--port=' + str(mysql_port), '--mysqlx=OFF', '--socket=' + str(socket_file), '--pid-file=' + str(scratch / 'mysql.pid')], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        stack.callback(stop, db)
        mysql = [str(args.mysql_bin / 'mysql'), '--no-defaults', '--protocol=SOCKET', '--socket=' + str(socket_file), '--user=root', '--batch', '--skip-column-names', '--default-character-set=utf8mb4']
        def sql(text, schema=False):
            return subprocess.run(mysql + (['--database=ddalkkak_auth_test'] if schema else []), input=text, text=True, capture_output=True)
        wait(lambda: sql('SELECT 1').returncode == 0, db)
        def execute(text, schema=False):
            r = sql(text, schema)
            if r.returncode: raise RuntimeError('Disposable schema/fixture step failed: ' + r.stderr[:160])
        execute('CREATE DATABASE ddalkkak_auth_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;')
        for name in ['01_schema_mysql84.sql','03_immutability.sql','04_matching_delta.sql','05_review_delta.sql','06_change_delta.sql','07_delivery_delta.sql','08_direct_invitation_delta.sql','09_social_signup_delta.sql','10_policy_lifecycle_delta.sql']:
            execute((project / 'docs/service-design-v3/DB' / name).read_text(), True)
        execute((project / 'docs/implementation/16_feedback/demo.sql').read_text(), True)
        execute((project / 'docs/service-design-v3/verification/fixture_synthetic.sql').read_text(), True)
        execute((project / 'docs/implementation/02_profile/기술_기준데이터.sql').read_text(), True)
        password = secrets.token_urlsafe(30)
        execute(f"CREATE USER 'policy_test'@'127.0.0.1' IDENTIFIED BY '{password}'; GRANT SELECT,INSERT,UPDATE,DELETE ON ddalkkak_auth_test.* TO 'policy_test'@'127.0.0.1';")
        env = os.environ | {'JAVA_HOME':str(args.java_home), 'DB_HOST':'127.0.0.1', 'DB_PORT':str(mysql_port), 'DB_NAME':'ddalkkak_auth_test', 'V3_DB_NAME':'ddalkkak_auth_test', 'DB_USERNAME':'policy_test', 'DB_PASSWORD':password, 'JAVA_PORT':str(java_port), 'JWT_ENABLED':str(args.mode == 'jwt').lower(), 'JWT_SECRET_BASE64':base64.b64encode(secrets.token_bytes(48)).decode(), 'JWT_ACCESS_SECONDS':str(args.access_seconds), 'JWT_REFRESH_SECONDS':'1800', 'AI_WORKER_ENABLED':'true', 'AI_SERVICE_TOKEN':secrets.token_urlsafe(32), 'AI_BASE_URL':'http://127.0.0.1:' + str(port()), 'AI_TIMEOUT_SECONDS':'1', 'MATCHING_WORKER_ENABLED':'false', 'SESSION_COOKIE_SECURE':'false', 'AI_SNAPSHOT_DIRECTORY':str(scratch/'ai-snapshots'), 'RUN_POLICY_INTEGRATION':'true', 'RUN_AUTH_INTEGRATION':'true', 'RUN_SOCIAL_DB_INTEGRATION':'true', 'APP_SOCIAL_ENABLED':'false'}
        mvn = [str(args.maven), '-o', '-B', '-ntp', '-Dmaven.repo.local=' + str(args.maven_cache)]
        backend = copy / 'backend-java'
        if not args.skip_tests:
            print('Running isolated authentication compatibility tests.', flush=True)
            with (output/'backend-tests.log').open('w') as log:
                r = subprocess.run(mvn + ['-Dtest=AuthCapabilitiesHttpIntegrationTest,AuthHttpIntegrationTest,PolicyAccountHttpIntegrationTest,SocialSignupDatabaseTest,SocialLinkTest,SocialSessionBoundaryTest,SocialOAuthEntryTest','test'], cwd=backend, env=env, stdout=log, stderr=subprocess.STDOUT)
            reports = output/'backend-reports'; shutil.copytree(backend/'target/surefire-reports', reports, dirs_exist_ok=True)
            if r.returncode: raise RuntimeError('Authentication compatibility tests failed. Server was not started.')
        java_log = stack.enter_context((output/'java.log').open('w'))
        java = subprocess.Popen(mvn + ['spring-boot:run','-Dspring-boot.run.profiles=db'], cwd=backend, env=env, stdout=java_log, stderr=java_log, start_new_session=True)
        stack.callback(stop, java)
        origin = f'http://127.0.0.1:{java_port}/api/v1'
        def ready():
            try:
                with build_opener().open(origin+'/auth-capabilities', timeout=2) as r: return r.status == 200
            except OSError: return False
        wait(ready, java)
        class Browser:
            def __init__(self): self.jar=http.cookiejar.CookieJar(); self.http=build_opener(HTTPCookieProcessor(self.jar)); self.csrf=None
            def call(self, method, path, body=None, key=None):
                if method not in ['GET','HEAD'] and self.csrf is None: self.csrf=self.call('GET','/csrf')['token']
                headers={'Content-Type':'application/json'}
                if self.csrf: headers['X-CSRF-TOKEN']=self.csrf
                if key: headers['Idempotency-Key']=key
                raw=None if body is None else json.dumps(body).encode()
                with self.http.open(Request(origin+path,data=raw,headers=headers,method=method),timeout=15) as r: return json.load(r)['data']
        suffix=secrets.token_hex(3); synthetic_password='Synthetic-ui-only-password!'
        def account(label):
            b=Browser(); login='web_'+label+'_'+suffix; p=b.call('GET','/registration-policy'); m=b.call('POST','/members',{'loginId':login,'nickname':'검증_'+label+'_'+suffix,'password':synthetic_password,'termsVersion':p['terms']['version'],'privacyVersion':p['privacy']['version']}); b.call('POST','/sessions',{'loginId':login,'password':synthetic_password}); b.csrf=None
            return b, {'loginId':login,'memberId':m['memberId'],'nickname':m['nickname']}
        owner, o=account('owner'); dev, d=account('dev'); empty, e=account('empty'); social, so=account('social')
        def set_profile(method, url, data=None):
            return dev.call(method, url, data, secrets.token_hex(12)) if data else dev.call(method, url)
        skill=next(x for x in set_profile('GET','/skills?q=Java&limit=5')['items'] if x['name']=='Java')
        profile={'headline':'합성 검증 · 메뉴 예약 개발자','bio':'합성 실행 확인용 데이터입니다.','field':'WEB','skills':[{'skillId':skill['skillId']}],'matchingOptIn':False,'isPublic':False,'availableForNewWork':True,'expectedRowVersion':0,'consentVersion':set_profile('GET','/developer-profile-policy')['version']}
        saved=set_profile('PUT','/members/me/profile',profile)
        set_profile('POST','/members/me/experiences',{'expectedVersion':saved['rowVersion'],'title':'메뉴 안내','roleName':'개발자','summary':'메뉴와 가격을 안내하는 화면을 개발했습니다.','startMonth':'2026-01','endMonth':None,'ongoing':True,'portfolioUrl':None})
        profile.update(expectedRowVersion=set_profile('GET','/members/me/profile')['rowVersion'],isPublic=True,matchingOptIn=True)
        published=set_profile('PUT','/members/me/profile',profile)
        from datetime import datetime,timedelta,timezone
        deadline=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()
        def posting(label):
            draft=owner.call('POST','/drafts',{'title':'화면검증_'+label+'_'+suffix,'brief':'합성 입력으로 검증하는 메뉴 안내 작업','items':[{'kind':'FEATURE','audience':'COMMON','title':'메뉴 안내','text':'메뉴와 가격을 표시합니다.','state':'KNOWN'}],'budgetMode':'NEGOTIABLE','budgetAmountWon':None,'deadlineMode':'NEGOTIABLE','desiredCompletionDate':None},secrets.token_hex(12))
            return owner.call('POST','/postings',{'draftId':draft['draftId'],'expectedDraftVersion':draft['rowVersion'],'recruitDeadline':deadline,'confirmPublicContent':True},secrets.token_hex(12))
        def apply(row):
            return dev.call('POST','/postings/'+row['postingId']+'/applications',{'postingRevisionId':row['postingRevisionId'],'invitationId':None,'quoteAmountWon':3000000,'durationDays':21,'availableStartDate':None,'answers':[{'itemId':row['items'][0]['itemId'],'state':'INCLUDED','text':'합성 검증용 메뉴 화면을 구현합니다.'}],'workPlan':'메뉴 안내 화면을 개발합니다.','additionalCosts':'합성 거래이며 실제 청구는 없습니다.'},secrets.token_hex(12))
        delete_row=posting('삭제'); cancel_row=posting('취소'); apply(cancel_row); edit_row=posting('수정')
        contract_row=posting('계약'); app=apply(contract_row)
        offer=owner.call('POST','/postings/'+contract_row['postingId']+'/selection-offers',{'applicationId':app['applicationId'],'postingRevisionId':contract_row['postingRevisionId'],'applicationRevisionId':app['applicationRevisionId'],'expectedApplicationVersion':app['rowVersion'],'expectedPostingVersion':contract_row['rowVersion'],'expiresAt':deadline},secrets.token_hex(12))
        accepted=dev.call('POST','/selection-offers/'+offer['offerId']+'/accept',{'postingRevisionId':contract_row['postingRevisionId'],'applicationRevisionId':app['applicationRevisionId'],'expectedApplicationVersion':app['rowVersion']},secrets.token_hex(12))
        # Seed a real change notification without exposing any non-synthetic data.
        owner.call('POST','/postings/'+cancel_row['postingId']+'/revisions',{'expectedPostingVersion':cancel_row['rowVersion'],'basePostingRevisionId':cancel_row['postingRevisionId'],'title':cancel_row['title'],'brief':cancel_row['brief'],'items':[{k:v for k,v in x.items() if k!='itemId'} for x in cancel_row['items']],'budgetMode':'AMOUNT','budgetAmountWon':4200000,'deadlineMode':'NEGOTIABLE','desiredCompletionDate':None},secrets.token_hex(12))
        execute("UPDATE members SET password_hash=NULL WHERE id="+so['memberId']+';', True)
        # Only this private local file contains a disposable authenticated cookie.
        social_cookies=[{'name':c.name,'value':c.value,'domain':'127.0.0.1','path':c.path,'httpOnly':True,'secure':False,'sameSite':'Lax'} for c in social.jar]
        private=output/'private-seed.json';private.write_text(json.dumps({'socialCookies':social_cookies}));private.chmod(0o600)
        vue_log=stack.enter_context((output/'vue.log').open('w'))
        frontend=project/'frontend-vue'
        vue=subprocess.Popen([str(frontend/'node_modules/.bin/vite'),'--host','127.0.0.1','--port',str(vue_port),'--strictPort'],cwd=frontend,env=os.environ|{'DL_JAVA_ORIGIN':f'http://127.0.0.1:{java_port}'},stdout=vue_log,stderr=vue_log,start_new_session=True)
        stack.callback(stop,vue)
        vue_origin=f'http://127.0.0.1:{vue_port}'
        def vue_ready():
            try:
                with build_opener().open(vue_origin+'/team/',timeout=2) as r:return r.status==200
            except OSError:return False
        wait(vue_ready,vue)
        state={'origin':vue_origin,'apiOrigin':origin,'mode':args.mode,'accessSeconds':args.access_seconds,'source':'SYNTHETIC_ONLY','users':{'owner':o,'developer':d,'empty':e,'social':so},'postings':{'delete':delete_row,'cancel':cancel_row,'edit':edit_row,'contract':contract_row},'workspaceId':accepted['workspaceId'],'scratch':str(scratch)}
        (output/'ready.json').write_text(json.dumps(state,ensure_ascii=False,indent=2));print('READY '+vue_origin+'/team/',flush=True)
        while java.poll() is None and vue.poll() is None and db.poll() is None:time.sleep(1)


if __name__=='__main__':
    signal.signal(signal.SIGTERM,lambda *_:(_ for _ in ()).throw(SystemExit(0)))
    try:main()
    except KeyboardInterrupt:pass
