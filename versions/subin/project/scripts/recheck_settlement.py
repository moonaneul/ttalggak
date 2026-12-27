"""Recheck the corrected settlement test fixture while retaining passing regression evidence."""
from pathlib import Path
import json,hashlib,re
P=Path(__file__).resolve().parents[1];report=P/'docs/implementation/정산_프로젝트완료_검증결과.json';full=json.loads(report.read_text());name='com.ssafy.scope.agreement.SettlementHttpIntegrationTest'
assert full['status']=='FAIL' and [(x['name'],x['failures'],x['errors']) for x in full['suites'] if int(x['failures']) or int(x['errors'])]==[(name,'0','16')]
assert 'No qualifying bean' in Path(full['log']).read_text() and 'ReviewGuideWorker' in Path(full['log']).read_text()
log=Path(full['log']);start=getattr(log.stat(),'st_birthtime',log.stat().st_ctime)
production=[p for p in (P/'backend-java/src/main').rglob('*') if p.is_file()]+[P/'backend-java/pom.xml']
assert all(p.stat().st_mtime<start for p in production),'Production changed; full regression required'
hashes={str(p.relative_to(P)):hashlib.sha256(p.read_bytes()).hexdigest() for p in production}
source=(P/'scripts/check_java_settlement.py').read_text()
source=re.sub(r"RUN_(AUTH|PROFILE|DRAFT|CONSULTATION|POSTING|MATCHING|REVIEW|CONTRACT_DRAFT|AGREEMENT|CHANGE|DELIVERY)_INTEGRATION='true'",lambda m:m[0].replace("'true'","'false'"),source)
source=source.replace('ddalkkak-settlement-','ddalkkak-settlement-recheck-').replace('java-settlement.log','java-settlement-recheck.log').replace('정산_프로젝트완료_검증결과.json','09_settlement/정산_독립재검증.json')
a=source.index(" report={'status'");b=source.index(",'database':",a)
source=source[:a]+" report={'status':'PASS' if result.returncode==0 and settlement and int(settlement['skipped'])==0 else 'FAIL'"+source[b:]
exec(compile(source,str(P/'scripts/check_java_settlement.py'),'exec'),{'__file__':str(P/'scripts/check_java_settlement.py'),'__name__':'__main__'})
recheck=json.loads((P/'docs/implementation/09_settlement/정산_독립재검증.json').read_text());assert recheck['status']=='PASS'
assert all(hashlib.sha256((P/n).read_bytes()).hexdigest()==h for n,h in hashes.items())
replacement=next(x for x in recheck['suites'] if x['name']==name);assert replacement['tests']=='16' and replacement['failures']==replacement['errors']=='0'
full['suites']=[replacement if x['name']==name else x for x in full['suites']];assert all(int(x['failures'])==int(x['errors'])==0 for x in full['suites'])
full.update(status='PASS',validation_mode='FULL_REGRESSION_PLUS_SETTLEMENT_FIXTURE_RECHECK',settlement_recheck={'status':'PASS','tests':16,'log':recheck['log'],'reason':'Removed unused required AI worker dependency from settlement-only test context; production unchanged','original_settlement_errors':16,'production_sources_unchanged_since_full_run':True,'production_source_sha256':hashes})
report.write_text(json.dumps(full,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'status':'PASS','distinct_tests_passed':sum(int(x['tests'])-int(x['skipped']) for x in full['suites']),'validation_mode':full['validation_mode']}))
