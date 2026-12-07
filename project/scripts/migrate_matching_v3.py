"""Apply the checked additive matching delta only to the separate v3 development DB."""
from pathlib import Path
import json,hashlib,sys
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1]
def main():
 m=LocalMySQL();db='ddalkkak_dev_v3';assert db!=m.database
 delta=P/'docs/service-design-v3/DB/04_matching_delta.sql';digest=hashlib.sha256(delta.read_bytes()).hexdigest()
 expected={('invitations',n) for n in ['posting_revision_id','message','response_hours','row_version']}|{('applications',n) for n in ['source_invitation_id','entry_route']}
 present=set(tuple(line.split('\t')) for line in m.must_sql("SELECT table_name,column_name FROM information_schema.columns WHERE table_schema='ddalkkak_dev_v3' AND table_name IN ('invitations','applications')").splitlines())&expected
 state=P/'.tools/mysql-local/v3-matching-migration.json'
 if present:
  if present!=expected or not state.exists() or json.loads(state.read_text()).get('sha256')!=digest:raise RuntimeError('Partial or unrecognized matching migration; refusing to replay DDL')
  status='ALREADY_APPLIED'
 else:
  names=m.must_sql('SELECT table_name FROM information_schema.tables WHERE table_schema='+m.quote(m.database)).splitlines()
  before={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in names}
  assert int(m.must_sql("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='ddalkkak_dev_v3'"))==62
  m.must_sql(delta.read_text(),database=db)
  after={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in names};assert before==after
  state.write_text(json.dumps({'status':'APPLIED','database':db,'sha256':digest,'legacy_row_counts_preserved':True},indent=2));state.chmod(0o600);status='APPLIED'
 out={'status':status,'database':db,'tables':62,'added_columns':6,'legacy_database_modified':False,'sha256':digest}
 (P/'docs/implementation/04_matching').mkdir(parents=True,exist_ok=True);(P/'docs/implementation/04_matching/DB_추가적용.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(json.dumps(out,ensure_ascii=False))
if __name__=='__main__':
 try:main()
 except Exception as ex:print(str(ex),file=sys.stderr);raise SystemExit(1)
