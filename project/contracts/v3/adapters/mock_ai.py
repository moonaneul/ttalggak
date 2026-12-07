"""Contract-only stub: validates requests and returns explicit model-not-configured. Not an AI implementation."""
import os,secrets,hashlib
from fastapi import FastAPI,Request,Header
from fastapi.responses import JSONResponse
from pydantic import TypeAdapter,ValidationError
from models import Request as AnalysisRequest,VERSION
app=FastAPI(title='딸깍 v3 AI 연동 시작점',version=VERSION)
@app.get('/health')
def health():return {'contract_version':VERSION,'mode':'MODEL_NOT_CONFIGURED'}
@app.post('/internal/v3/analyses')
async def analyse(request:Request,x_internal_token:str|None=Header(default=None),x_request_sha256:str|None=Header(default=None)):
 expected=os.getenv('AI_SERVICE_TOKEN','')
 if not expected or not secrets.compare_digest(x_internal_token or '',expected):return JSONResponse(status_code=401,content={'error':{'code':'INTERNAL_AUTH_REQUIRED','message':'내부 인증 필요'}})
 raw=await request.body()
 if len(raw)>262144:return JSONResponse(status_code=413,content={'error':{'code':'REQUEST_TOO_LARGE','message':'요청 크기 초과'}})
 if x_request_sha256!=hashlib.sha256(raw).hexdigest():return JSONResponse(status_code=400,content={'error':{'code':'REQUEST_HASH_MISMATCH','message':'전송 바이트 해시 불일치'}})
 try:q=TypeAdapter(AnalysisRequest).validate_json(raw)
 except ValidationError:return JSONResponse(status_code=422,content={'error':{'code':'INVALID_REQUEST','message':'요청 규격 불일치'}})
 return JSONResponse(status_code=503,content={'schema_version':VERSION,'request_id':q.request_id,'task':q.task,'context_echo':q.context.model_dump(),'status':'ERROR','result':None,'used_source_ids':[],'warnings':[],'error':{'code':'MODEL_NOT_CONFIGURED','message':'수빈 담당 분석 핸들러 구현 필요','retryable':False}})
