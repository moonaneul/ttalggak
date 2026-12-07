"""Read/transactional native MySQL fixture checks. No permanent test writes."""
from pathlib import Path
from decimal import Decimal
import hashlib,json,re,sys,subprocess,time
from mysql_local import LocalMySQL,ROOT
REFERENCE=ROOT/'infra/db/fixture-reference.json'
def verify():
 m=LocalMySQL()
 if not m.running():raise RuntimeError('Project DB not running')
 reference=json.loads(REFERENCE.read_text(encoding='utf-8'));schema=reference['schema'];expected=reference['tables']
 checks=[];negatives=[]
 def ck(name,v,detail=None):
  checks.append({'check':name,'passed':bool(v),'detail':detail})
  if not v:raise AssertionError(name)
 def scalar(sql,app=False):return m.must_sql(sql,database=m.database,app=app)
 def lit(v):
  if v is None:return 'NULL'
  if isinstance(v,(int,float,Decimal)):return str(v)
  return 'CONVERT(0x'+str(v).encode().hex()+' USING utf8mb4)'
 def replace_params(sql,values):
  parts=sql.split('?');assert len(parts)==len(values)+1
  return ''.join(p+(lit(values[i]) if i<len(values) else '') for i,p in enumerate(parts))
 def snapshot():
  queries=[]
  for t,meta in schema.items():
   pairs=[]
   for c in meta['columns']:
    name=c['name'];expr=f'`{name}`'
    if c['type'].startswith('DATETIME'):expr=f"DATE_FORMAT(`{name}`,'%Y-%m-%d %H:%i:%s.%f')"
    pairs.extend(["'"+name+"'",expr])
   queries.append(f"SELECT JSON_OBJECT('_table','{t}','row',JSON_OBJECT("+','.join(pairs)+f')) FROM `{t}` ORDER BY id;')
  result={t:[] for t in schema}
  raw=scalar('\n'.join(queries))
  for line in raw.splitlines():
   obj=json.loads(line,parse_float=Decimal);result[obj['_table']].append(obj['row'])
  return result
 def normalized(row,meta):
  result={}
  for c in meta['columns']:
   k=c['name'];v=row[k]
   if v is not None and c['type']=='JSON' and isinstance(v,str):v=json.loads(v,parse_float=Decimal)
   if v is not None and c['type'].startswith(('DECIMAL','DOUBLE','FLOAT')):v=Decimal(str(v))
   result[k]=v
  return result
 server=json.loads(scalar("SELECT JSON_OBJECT('version',VERSION(),'version_with_update',@@version_with_update,'port',@@port,'datadir',@@datadir,'charset',@@character_set_server,'collation',@@collation_server,'time_zone',@@session.time_zone,'foreign_key_checks',@@foreign_key_checks);"))
 ck('pinned package update version',server['version_with_update']=='8.4.13.1',server['version_with_update'])
 ck('server is project-owned',Path(server['datadir']).resolve()==(ROOT/'storage/mysql84/data').resolve())
 ck('local port / UTF8 / UTC / FK enabled',server['port']==m.port and server['charset']=='utf8mb4' and server['collation']=='utf8mb4_0900_ai_ci' and server['time_zone']=='+00:00' and server['foreign_key_checks']==1)
 ck('actual application account works',scalar('SELECT CURRENT_USER();',True)==m.user+'@127.0.0.1')
 ck('app cannot read mysql.user',m.sql('SELECT authentication_string FROM mysql.user LIMIT 1;',database=m.database,app=True).returncode!=0)
 grants=scalar('SHOW GRANTS FOR CURRENT_USER;',True)
 ck('app privileges contain no schema/admin authority',not any(w in grants.upper() for w in ['ALL PRIVILEGES','CREATE','DROP','ALTER','GRANT OPTION','SUPER']))
 table_names=set(scalar("SELECT table_name FROM information_schema.tables WHERE table_schema=DATABASE() AND table_type='BASE TABLE';").splitlines())
 ck('41 exact table names',table_names==set(schema))
 trigger_sql=(ROOT/'infra/db/original-v2/02_immutability_triggers_mysql8.sql').read_text(encoding='utf-8');expected_triggers=set(re.findall(r'CREATE TRIGGER (\w+)',trigger_sql))
 triggers=set(scalar('SELECT trigger_name FROM information_schema.triggers WHERE trigger_schema=DATABASE();').splitlines())
 ck('all 38 native protection triggers installed',len(triggers)==len(expected_triggers)==38 and triggers==expected_triggers)
 before=snapshot();counts={t:len(v) for t,v in before.items()};ck('1590 rows loaded',sum(counts.values())==1590)
 for t in schema:
  ck(t+' every row and field equals source', [normalized(x,schema[t]) for x in before[t]]==[normalized(x,schema[t]) for x in expected[t]],{'rows':counts[t]})
 fk_count=0
 for t,meta in schema.items():
  for f in meta['fks']:
   join=' AND '.join(f'c.`{a}`=p.`{b}`' for a,b in zip(f['columns'],f['keys']));nonnull=' AND '.join(f'c.`{a}` IS NOT NULL' for a in f['columns'])
   sql=f"SELECT COUNT(*) FROM `{t}` c LEFT JOIN `{f['parent']}` p ON {join} WHERE {nonnull} AND p.`{f['keys'][0]}` IS NULL;"
   ck('no orphan '+t+' -> '+f['parent']+' '+','.join(f['columns']),scalar(sql)=='0');fk_count+=1
 actual_fk=int(scalar("SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE() AND constraint_type='FOREIGN KEY';"));ck('111 native FK constraints',actual_fk==fk_count==111)
 # Same negative operations as earlier logical validation, now against native InnoDB and triggers.
 source=reference['negative_cases']
 def rejected(name,sql,code):
  r=m.sql('START TRANSACTION;\n'+sql+';\nROLLBACK;',database=m.database,app=True)
  match=re.search(r'ERROR (\d+)',r.stderr);actual=int(match[1]) if match else None
  ck(name,r.returncode!=0 and actual==code,{'expected_error':code,'observed_error':actual})
  negatives.append({'name':name,'rejected':True,'mysql_error_code':actual})
 for x in source:
  rejected(x['name'],replace_params(x['sql'],x['parameters']),x['expected_mysql_error'])
 # Direct CHECK tests avoid claiming append-only rejection proves numeric validation.
 pr=expected['posting_revisions'][0].copy();pr.update(id=90001,revision_no=90001,budget_min=-1)
 rejected('direct negative budget CHECK', 'INSERT INTO posting_revisions ('+','.join(pr)+') VALUES ('+','.join(lit(v) for v in pr.values())+')',3819)
 rejected('invalid work request kind CHECK',"UPDATE work_requests SET kind='INVALID' WHERE id=6",3819)
 rejected('oversize document metadata CHECK','UPDATE documents SET size_bytes=10485761 WHERE id=1',3819)
 # Transactions exercise multilingual text, compare-and-set and rollback semantics.
 text='가상😀왕복검증';sql='START TRANSACTION;UPDATE members SET nickname='+lit(text)+' WHERE id=1;SELECT nickname='+lit(text)+' FROM members WHERE id=1;ROLLBACK;'
 ck('Hangul and emoji roundtrip with rollback',scalar(sql,True)=='1')
 draft=next(r for r in expected['agreement_revisions'] if r['workspace_id']==1 and r['status']=='DRAFT');rid=draft['id'];old=draft['row_version']
 sql=f"START TRANSACTION;UPDATE agreement_revisions SET row_version=row_version+1 WHERE id={rid} AND status='DRAFT' AND row_version={old};SELECT ROW_COUNT();UPDATE agreement_revisions SET row_version=row_version+1 WHERE id={rid} AND status='DRAFT' AND row_version={old};SELECT ROW_COUNT();ROLLBACK;"
 ck('first CAS writes 1 / stale CAS writes 0',scalar(sql,True).splitlines()==['1','0'])
 sql="START TRANSACTION;INSERT INTO audit_events(id,created_at,event_key,event_type,target_kind,details_json,request_id) VALUES(90002,'2026-12-04','mysql84-rollback-test','TEST','TEST','{}','local-db-verify');SELECT COUNT(*) FROM audit_events WHERE id=90002;ROLLBACK;SELECT COUNT(*) FROM audit_events WHERE id=90002;"
 ck('explicit multi-write rollback preserves no partial record',scalar(sql,True).splitlines()==['1','0'])
 # Real overlapping connections use an isolated temporary DRAFT, never a user's active revision.
 test_id=90003
 ck('parallel probe ID unused',scalar(f'SELECT COUNT(*) FROM agreement_revisions WHERE id={test_id};')=='0')
 columns=[c['name'] for c in schema['agreement_revisions']['columns'] if not c['generated']]
 values=[str(test_id) if k in ['id','revision_no'] else '0' if k=='row_version' else f'`{k}`' for k in columns]
 scalar('INSERT INTO agreement_revisions ('+','.join(columns)+') SELECT '+','.join(values)+f' FROM agreement_revisions WHERE id={rid};',True)
 process=None
 try:
  args=[str(m.bin/'mysql'),'--no-defaults','--protocol=TCP','--host=127.0.0.1','--port='+str(m.port),'--user='+m.user,'--ssl-mode=REQUIRED','--batch','--raw','--skip-column-names','--unbuffered','--database='+m.database]
  import os
  env=os.environ.copy();env['MYSQL_PWD']=m.env['DB_PASSWORD']
  process=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',env=env)
  process.stdin.write(f"START TRANSACTION;UPDATE agreement_revisions SET row_version=row_version+1 WHERE id={test_id} AND row_version=0;SELECT ROW_COUNT();SELECT SLEEP(1);COMMIT;\n");process.stdin.close()
  first=process.stdout.readline().strip();ck('parallel writer A acquired row lock',first=='1' and process.poll() is None)
  began=time.monotonic();second=scalar(f"START TRANSACTION;UPDATE agreement_revisions SET row_version=row_version+1 WHERE id={test_id} AND row_version=0;SELECT ROW_COUNT();ROLLBACK;",True);elapsed=time.monotonic()-began
  process.wait(timeout=10);ck('overlapping writer B waited and stale CAS affected zero',process.returncode==0 and second=='0' and elapsed>=.3,{'blocked_seconds':round(elapsed,3)})
 finally:
  if process and process.poll() is None:process.terminate();process.wait(timeout=10)
  scalar(f"DELETE FROM agreement_revisions WHERE id={test_id} AND status='DRAFT' AND revision_no={test_id};",True)
 ck('all test transactions left every record unchanged',snapshot()==before)
 report={'date':'2026-12-04','status':'PASS','engine':'Native MySQL/InnoDB','server':server,'database':m.database,'source_kind':'SYNTHETIC_ONLY','real_records_loaded':0,'tables':len(schema),'records':sum(counts.values()),'record_counts':counts,'native_triggers':len(triggers),'native_foreign_keys':actual_fk,'executed_negative_cases':len(negatives),'negative_cases':negatives,'checks_passed':len(checks),'checks':checks,'records_unchanged_after_tests':True,'java_connectivity_checked_separately':True,'business_api_authorization_executed':False,'actual_parallel_two_connection_tests':True,'application_clock':'fixture source as of 2026-12-03T03:00:00Z; no current-clock deadline assertions'}
 p=ROOT/'verification/mysql84-native-validation.json';p.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 return report
if __name__=='__main__':
 try:
  r=verify();print(json.dumps({k:r[k] for k in ['status','tables','records','native_triggers','native_foreign_keys','executed_negative_cases','checks_passed']},ensure_ascii=False,indent=2))
 except Exception as e:print(str(e),file=sys.stderr);sys.exit(1)
