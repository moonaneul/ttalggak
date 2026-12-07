"""Add current-proposal bindings to existing question history in the separate v3 DB."""
from pathlib import Path
import hashlib,json,sys
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1]
def main():
 m=LocalMySQL();db='ddalkkak_dev_v3';assert db!=m.database
 p=P/'docs/service-design-v3/DB/05_review_delta.sql';digest=hashlib.sha256(p.read_bytes()).hexdigest();expected={'application_revision_id','source_ai_run_id'}
 found=set(m.must_sql("SELECT column_name FROM information_schema.columns WHERE table_schema='ddalkkak_dev_v3' AND table_name='clarification_threads'").splitlines())&expected
 state=P/'.tools/mysql-local/v3-review-migration.json'
 if found:
  if found!=expected or not state.exists() or json.loads(state.read_text()).get('sha256')!=digest:raise RuntimeError('Partial/unrecognized review migration; refusing to replay DDL')
  status='ALREADY_APPLIED'
 else:
  names=m.must_sql('SELECT table_name FROM information_schema.tables WHERE table_schema='+m.quote(m.database)).splitlines();before={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in names}
  assert int(m.must_sql("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='ddalkkak_dev_v3'"))==62
  m.must_sql(p.read_text(),database=db);after={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in names};assert before==after
  state.write_text(json.dumps({'status':'APPLIED','database':db,'sha256':digest,'legacy_row_counts_preserved':True},indent=2));state.chmod(0o600);status='APPLIED'
 out={'status':status,'database':db,'tables':62,'added_columns':2,'legacy_database_modified':False,'legacy_unbound_threads_relabelled':False,'sha256':digest}
 (P/'docs/implementation/05_review').mkdir(parents=True,exist_ok=True);(P/'docs/implementation/05_review/DB_추가적용.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(json.dumps(out,ensure_ascii=False))
if __name__=='__main__':
 try:main()
 except Exception as ex:print(str(ex),file=sys.stderr);raise SystemExit(1)
