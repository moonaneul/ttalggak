"""Live isolated Windows check for a pinned synthetic contract only."""
from pathlib import Path
from contextlib import nullcontext
from isolated_payment_db import payment_database, verify_installation
import argparse, json, os, secrets, socket, subprocess, time, uuid
import shutil, tempfile
import xml.etree.ElementTree as ET
import legal_kb as kb
import prepare_local_contract_runtime as rt
from local_trial_cases import make_case, SECOND_CASE
from legal_snapshots import BASELINE, configured_index, refresh_settings
from datetime import datetime
import contract_transport as wire

MODULE=kb.HERE
TOOLS=Path.home()/"AppData/Local/ttalggak-contract-tools"
BACKEND=MODULE.parent/"backend-java"
if not (BACKEND/"pom.xml").exists():
    BACKEND=MODULE.parents[2]/"java-http-check-2/project/backend-java"


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try: proc.wait(timeout=8)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait(timeout=8)


def browser_build(frontend,dist,browser_name):
    for relative in ("tests/contract-browser.mjs","src/team/ContractIntelligencePanel.vue","src/team/contract-intelligence-view.ts"):
        kb.need((frontend/relative).read_bytes()==(MODULE.parent/"frontend-vue"/relative).read_bytes(),"CHECK_UI_COPY:"+relative)
    node=shutil.which("node.exe")
    browser_exe={"chrome":Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
                 "edge":Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")}[browser_name]
    kb.need(node and browser_exe.is_file(),"SELECTED_BROWSER_AND_NODE_REQUIRED")
    print("ISOLATED_BROWSER",browser_name,flush=True)
    config=dict(CONTRACT_BROWSER_DIST=dist,CONTRACT_BROWSER_EXE=str(browser_exe),
                CONTRACT_BROWSER_NODE=node,CONTRACT_BROWSER_FRONTEND=str(frontend))
    clean={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","PATH","TEMP","TMP","USERPROFILE",
            "LOCALAPPDATA","APPDATA","COMSPEC","SYSTEMDRIVE","PROGRAMFILES","PROGRAMFILES(X86)","NUMBER_OF_PROCESSORS"}}
    subprocess.run([node,"tests/contract-browser.mjs","--build"],cwd=frontend,check=True,timeout=150,
        env={**clean,**config,"VITE_CONTRACT_INTELLIGENCE_ENABLED":"true",
             "VITE_CONTRACT_PAYMENT_REVIEW":"true","VITE_CONTRACT_CLAUSES_ENABLED":"true"})
    return config


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--check-only",action="store_true")
    parser.add_argument("--verified-refresh",type=Path,
                        help="Reviewed verification directory. Requires the current Seoul date, no replay clock.")
    parser.add_argument("--maven-repo",type=Path,default=TOOLS/"maven-repository",
                        help="Writable offline Maven cache containing the team's pinned dependencies")
    parser.add_argument("--frontend", type=Path, help="Vue checkout with preinstalled dependencies and matching contract files")
    parser.add_argument("--with-browser",action="store_true",help="Run both synthetic roles in temporary local browser profiles")
    parser.add_argument("--browser",choices=["chrome","edge"],default="chrome")
    parser.add_argument("--with-clauses",action="store_true",help="Also verify all contract clause checks in the isolated DB run")
    parser.add_argument("--with-isolated-db",action="store_true",help="Start a NEW private MySQL 8.0.46 test instance and exercise Spring participant access")
    parser.add_argument("--with-replies",action="store_true",help="Run selected clarification threads on isolated DB and local model")
    opts=parser.parse_args()
    if opts.with_replies:
        opts.with_isolated_db=opts.with_clauses=True
    if opts.with_browser and not opts.with_clauses:
        parser.error("--with-browser requires --with-isolated-db --with-clauses")
    if opts.with_clauses and not opts.with_isolated_db:
        parser.error("--with-clauses requires --with-isolated-db")
    with (tempfile.TemporaryDirectory(prefix="contract-browser-",dir=MODULE/"data") if opts.with_browser else nullcontext()) as root:
        verify(opts,str(Path(root)/"dist") if root else None)


def verify(opts,dist):
    frontend=opts.frontend.resolve() if opts.frontend else MODULE.parent/"frontend-vue"
    if not opts.frontend and not (frontend/"node_modules/vue").is_dir():
        frontend=MODULE.parents[2]/"vue-connection-check/project/frontend-vue"
    if opts.with_isolated_db:
        verify_installation(BACKEND)
        for relative in () if opts.with_replies else ("tests/contract-payment-render.mjs","src/team/ContractIntelligencePanel.vue","src/team/contract-intelligence-view.ts"):
            kb.need((frontend/relative).read_bytes()==(MODULE.parent/"frontend-vue"/relative).read_bytes(),"CHECK_UI_COPY:"+relative)
        print("ISOLATED_DB_PREREQUISITES_VERIFIED: MySQL 8.0.46 compatibility only",flush=True)
    rt.hardware_gate()
    root=Path.home()/"AppData/Local/ttalggak-contract-model-b12925"
    model=rt.check_file(root/rt.MODEL_NAME,2497280448,rt.MODEL_SHA)
    archive=rt.check_file(root/rt.ASSET_NAME,25565854,"bb77c3c30e86952e6d049f3ccfea9b87d7c8a68e43f69cd46be1a24930307c55")
    kb.need((root/"cpu").is_dir(),"REQUIRE_INSTALLED_RUNTIME")
    server=rt.install_archive(archive,root/"cpu")
    py=TOOLS/"contract-venv/Scripts/python.exe"
    jdk=TOOLS/"temurin21/jdk-21.0.13.1+2"
    mvns=list((TOOLS/"maven-wrapper").rglob("apache-maven-3.10.2/*/bin/mvn.cmd"))
    kb.need(len(mvns)==1 and py.is_file() and (jdk/"bin/java.exe").is_file(),"ISOLATED_TOOLS_REQUIRED")
    for path in (MODULE.parent/"backend-java/src").rglob("ContractIntelligence*.java"):
        dest=BACKEND/path.relative_to(MODULE.parent/"backend-java")
        kb.need(dest.is_file() and dest.read_bytes()==path.read_bytes(),"CHECKOUT_NOT_SYNCHRONIZED:"+path.name)
    data=MODULE/"data"
    settings = refresh_settings(opts.verified_refresh) if opts.verified_refresh else {
        "CONTRACT_AI_SNAPSHOT_SHA256":BASELINE, "CONTRACT_AI_REPLAY_20261221":"1"}
    index = configured_index(settings)
    day = index.as_of
    if opts.verified_refresh:
        kb.need(day == datetime.now(kb.KST).date().isoformat(), "REFRESH_DATE_NOT_TODAY")
    print("VERIFIED_SNAPSHOT", day, index.snapshot, flush=True)
    kb.need(opts.maven_repo.is_dir(),"OFFLINE_MAVEN_CACHE_REQUIRED")
    if opts.with_isolated_db:
        print("SYNTHETIC_LEGAL_SNAPSHOT_DATE",day,flush=True)
    basis=make_case(SECOND_CASE)
    kb.need(kb.content_hash(basis)=="6512613e1432ec8923e11f183720495c6440d9767e7c90441844ca98b5a2af46","CASE_CHANGED")
    print("LOCAL_PAYMENT_TOOLS_AND_SYNTHETIC_CASE_VERIFIED",flush=True)
    browser=browser_build(frontend,dist,opts.browser) if opts.with_browser else {}
    if opts.check_only: return
    # Use the same optional ASCII-only MySQL working root as verify_law_refresh.
    run_root = Path(os.getenv("CONTRACT_VERIFY_TMP") or data).resolve()
    run=run_root/("payment-http-"+time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3))
    run.mkdir()
    print(run,flush=True)
    (run/"request.json").write_bytes(kb.canonical({"schemaVersion":wire.SCHEMA,"task":wire.TASK,"requestId":str(uuid.uuid4()),
        "operation":"PREVIEW_ONLY","asOfKst":day,"basis":basis}))
    env={k:v for k,v in os.environ.items() if k.upper() in {"PATH","WINDIR","SYSTEMROOT","USERPROFILE","LOCALAPPDATA","APPDATA","TEMP","TMP","COMSPEC","PATHEXT","PROGRAMFILES","PROGRAMFILES(X86)","SYSTEMDRIVE","NUMBER_OF_PROCESSORS","PROCESSOR_ARCHITECTURE","OS"}}
    port=rt.free_port()
    kb.need(port!=8097,"INDEPENDENT_PORT_REQUIRED")
    token=secrets.token_urlsafe(32)
    cmd=[str(server),"-m",str(model),"--host","127.0.0.1","--port",str(port),"--api-key",token,"--alias",rt.ALIAS,"-c","16384","-np","1","-t","8","-ngl","0"]
    with (run/"model.log").open("xb") as log,(run/"api.log").open("xb") as api_log:
        llm=subprocess.Popen(cmd,cwd=server.parent,env=env,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            rt.wait_for_server(llm,port,token)
            rt.require_inference_auth(port)
            port_api=rt.free_port()
            env.update(settings,CONTRACT_AI_SERVICE_TOKEN=secrets.token_urlsafe(32),CONTRACT_AI_PORT=str(port_api))
            if opts.with_clauses: env["CONTRACT_AI_CLAUSES_ENABLED"]="1"
            api_env={**env,"CONTRACT_AI_MODEL_FILE":str(model),"CONTRACT_AI_PAYMENT_ENABLED":"1",
                     "CONTRACT_AI_MODEL_PORT":str(port),"CONTRACT_AI_LOCAL_MODEL_TOKEN":token}
            svc=subprocess.Popen([str(py),"-m","uvicorn","contract_api:create_app","--factory","--host","127.0.0.1",
                      "--port",str(port_api),"--loop","asyncio","--no-access-log","--no-proxy-headers"],cwd=MODULE,env=api_env,
                      stdout=api_log,stderr=api_log,creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                for _ in range(120):
                    kb.need(svc.poll() is None,"FASTAPI_NOT_STARTED")
                    try:
                        with socket.create_connection(("127.0.0.1",port_api),timeout=.4): break
                    except OSError: time.sleep(.5)
                else: raise kb.Blocked("FASTAPI_TIMEOUT")
                env.update(JAVA_HOME=str(jdk),CONTRACT_PAYMENT_HTTP_DIR=str(run))
                test="ContractIntelligencePaymentDbTest" if opts.with_isolated_db else "ContractIntelligencePaymentHttpTest"
                if opts.with_replies: test="ContractIntelligenceReplyBrowserTest" if opts.with_browser else "ContractIntelligenceReplyDbTest"
                if opts.with_isolated_db: env.pop("CONTRACT_PAYMENT_HTTP_DIR")
                db=payment_database(run,BACKEND,env,feedback_demo=opts.with_browser and opts.with_replies) if opts.with_isolated_db else nullcontext(env)
                with db as test_env:
                    if opts.with_browser:
                        ui_port=rt.free_port()
                        test_env.update(browser,CONTRACT_BROWSER_PORT=str(ui_port),
                                        APP_CORS_ALLOWED_ORIGINS=f"http://127.0.0.1:{ui_port}")
                    subprocess.run([env["COMSPEC"],"/d","/c",str(mvns[0]),"-o","-B","--no-transfer-progress",
                                    "-Dmaven.repo.local="+str(opts.maven_repo.resolve()),"-Dtest="+test,"test"],
                                   env=test_env,cwd=BACKEND,check=True,timeout=3300 if opts.with_clauses else 360)
                report=ET.parse(BACKEND/"target/surefire-reports"/("TEST-com.ssafy.scope.agreement."+test+".xml")).getroot()
                kb.need(report.get("tests")==("3" if opts.with_replies and not opts.with_browser else "1") and all(report.get(k)=="0" for k in ("errors","failures","skipped")),"MAVEN_NOT_VERIFIED")
                if opts.with_replies:
                    print("SELECTED_REPLY_BROWSER_PASS" if opts.with_browser else "SELECTED_REPLY_DB_HTTP_PASS", flush=True)
                    return
                wire_path=run/("db-wire.json" if opts.with_isolated_db else "wire.json")
                result=json.loads(wire_path.read_bytes())["final"]["response"]["paymentReview"]
                if opts.with_browser:
                    check=json.loads((run/"browser.json").read_bytes())
                    guard=json.loads(wire_path.read_bytes())["preview"]["response"]["preview"]["guard"]
                    kb.need(check["status"]=="BROWSER_PASS" and check["ownerReviews"]==13 and
                        check["developerReviews"]==2 and check["developerReadOnly"] and check["unsavedEditClearsResult"] and
                        all(check[k]==guard[k] for k in ("workspaceId","revisionId","snapshotHash")),"BROWSER_RUN_MISMATCH")
                    print("CONTRACT_BROWSER_OWNER_13_DEVELOPER_2_CHECKED",flush=True)
                print("JAVA_FASTAPI_QWEN_PAYMENT_HTTP_COMPLETED",result["status"],flush=True)
            finally: stop(svc)
        finally: stop(llm)
    env.pop("CONTRACT_AI_SERVICE_TOKEN",None)
    if opts.with_isolated_db:
        env["CONTRACT_PAYMENT_FIXTURE"]=str(wire_path)
        if opts.with_clauses: env["CONTRACT_CLAUSE_FIXTURE"]=str(run/"clauses.json")
        subprocess.run(["node.exe","tests/contract-payment-render.mjs"],env=env,cwd=frontend,check=True,timeout=120)
        if opts.with_clauses:
            states=json.loads((run/"clauses.json").read_bytes())["reviews"]
            from clause_review import RULES
            kb.need(set(states)==set(RULES),"MISSING_CLAUSE_RESULT")
            print("CLAUSE_DB_QWEN_VUE_CHECKED", {k:v["final"]["response"]["clauseReview"]["status"] for k,v in states.items()},flush=True)
        print("PAYMENT_DB_QWEN_VUE_CHECKED",result["status"],flush=True)
        return
    env.update(CONTRACT_PAYMENT_FIXTURE=str(run/"wire.json"),CONTRACT_UI_WIRE_FIXTURE=str(data/"vue-preview-synthetic.json"))
    if not (data/"vue-preview-synthetic.json").is_file(): env.pop("CONTRACT_UI_WIRE_FIXTURE")
    subprocess.run(["node.exe","--test","tests/contract-intelligence-view.test.ts"],env=env,cwd=MODULE.parent/"frontend-vue",check=True,timeout=60)
    print("PAYMENT_WIRE_UI_CHECKED",result["status"],flush=True)


if __name__=="__main__":
    try: main()
    except (kb.Blocked,RuntimeError,OSError,subprocess.SubprocessError,ValueError,KeyError,ET.ParseError) as exc:
        print("PAYMENT_INTEGRATION_BLOCKED",str(exc) if isinstance(exc,kb.Blocked) else type(exc).__name__)
        raise SystemExit(1)
