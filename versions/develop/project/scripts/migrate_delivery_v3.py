"""Add delivery correction observation and review-guide binding only to the separate v3 development DB."""
from pathlib import Path
import hashlib,json,sys
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1]
def main():
 m=LocalMySQL();db='ddalkkak_dev_v3';assert db!=m.database
 p=P/'docs/service-design-v3/DB/07_delivery_delta.sql';digest=hashlib.sha256(p.read_bytes()).hexdigest();expected={'work_requests.origin_criterion_id','work_requests.origin_observed_sequence','ai_runs.inspection_id'}
 found=set(m.must_sql("SELECT CONCAT(table_name,'.',column_name) FROM information_schema.columns WHERE table_schema='ddalkkak_dev_v3' AND ((table_name='work_requests' AND column_name IN ('origin_criterion_id','origin_observed_sequence')) OR (table_name='ai_runs' AND column_name='inspection_id'))").splitlines());state=P/'.tools/mysql-local/v3-delivery-migration.json'
 names=m.must_sql('SELECT table_name FROM information_schema.tables WHERE table_schema='+m.quote(m.database)).splitlines();before={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in names}
 if found:
  if found!=expected or not state.exists() or json.loads(state.read_text()).get('sha256')!=digest:raise RuntimeError('Partial/unrecognized delivery migration; refusing to replay DDL')
  status='ALREADY_APPLIED'
 else:
  assert int(m.must_sql("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='ddalkkak_dev_v3'"))==62
  m.must_sql(p.read_text(),database=db);state.write_text(json.dumps({'status':'APPLIED','database':db,'sha256':digest},indent=2));state.chmod(0o600);status='APPLIED'
 after={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in names};assert before==after
 out={'status':status,'database':db,'tables':62,'added_columns':3,'legacy_database_modified':False,'legacy_row_counts_preserved':True,'legacy_unbound_ai_jobs_relabelled':False,'sha256':digest};folder=P/'docs/implementation/08_delivery';folder.mkdir(parents=True,exist_ok=True);(folder/'DB_추가적용.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(json.dumps(out,ensure_ascii=False))
if __name__=='__main__':
 try:main()
 except Exception as ex:print(str(ex),file=sys.stderr);raise SystemExit(1)
