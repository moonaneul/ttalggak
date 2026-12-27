"""Actual localhost FastAPI HTTP smoke test, synthetic contract only, no model calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import urllib.request
import urllib.error
import uuid

import contract_transport as wire
import legal_kb as kb
from test_contract_basis import basis_fixture


def main():
    p=argparse.ArgumentParser();p.add_argument("--port",type=int,default=8097);p.add_argument("--as-of",required=True)
    p.add_argument("--write-java-fixture",action="store_true",help="write synthetic request only after successful HTTP checks")
    args=p.parse_args()
    if not 1024 <= args.port <= 65535: raise SystemExit("Invalid port")
    token=wire.validate_token(os.environ.get("CONTRACT_AI_SERVICE_TOKEN"))
    pin=os.environ.get("CONTRACT_AI_SNAPSHOT_SHA256", "")
    url=f"http://127.0.0.1:{args.port}/internal/contract-intelligence/v1/preview"
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs): return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def call(req, auth, sha=None):
        body=kb.canonical(req); sha=sha or hashlib.sha256(body).hexdigest()
        request=urllib.request.Request(url,data=body,headers={"Content-Type":"application/json","X-Contract-Token":auth,"X-Request-SHA256":sha})
        try:
            with opener.open(request,timeout=20) as response:
                raw=response.read(wire.MAX_RESPONSE+1)
                if len(raw)>wire.MAX_RESPONSE: raise RuntimeError("oversize")
                return response.status,json.loads(raw),len(raw)
        except urllib.error.HTTPError as e:return e.code,None,0
    r={"schemaVersion":wire.SCHEMA,"requestId":str(uuid.uuid4()),"task":wire.TASK,"operation":"PREVIEW_ONLY","asOfKst":args.as_of,"basis":basis_fixture(True)}
    status,out,size=call(r,token)
    if status!=200:raise SystemExit(f"FAIL: HTTP {status}; no fallback")
    if not (out["requestId"]==r["requestId"] and out["requestSha256"]==kb.content_hash(r) and out["modelCalled"] is False
            and out["allowCommit"] is False and out["preview"]["facts"]["items"]==r["basis"]["items"]
            and out["legalEvidence"]["snapshotSha256"]==pin and out["legalEvidence"]["legalDecision"]=="NOT_EXECUTED"):
        raise SystemExit("FAIL: response mismatch")
    print(f"PASS: real local HTTP preview, {size} bytes, no inference")
    for request,auth,sha,expected in ((r,"x"*64 if token!="x"*64 else "y"*64,None,401),(r,token,"0"*64,422),
                                      ({**r,"operation":"ANALYZE"},token,None,503)):
        status,_,_=call(request,auth,sha)
        if status != expected:raise SystemExit(f"FAIL: expected {expected}, got {status}")
        print(f"PASS: HTTP {status}")
    if args.write_java_fixture:
        path=kb.HERE / "data" / "java-wire-request.json"
        path.parent.mkdir(exist_ok=True);path.write_bytes(kb.canonical(r))
        print(f"Synthetic Java request fixture: {path}")


if __name__=="__main__":main()
