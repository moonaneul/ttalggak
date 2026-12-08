"""Apply only the additive direct invitation snapshot table to the current v3 DB."""
from pathlib import Path
import hashlib,json,sys
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1]
def main():
 m=LocalMySQL();db='ddalkkak_dev_v3';assert db!=m.database
 p=P/'docs/service-design-v3/DB/08_direct_invitation_delta.sql';digest=hashlib.sha256(p.read_bytes()).hexdigest();state=P/'.tools/mysql-local/v3-direct-migration.json'
 names=m.must_sql('SELECT table_name FROM information_schema.tables WHERE table_schema='+m.quote(m.database)).splitlines();before={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in names}
 exists=int(m.must_sql("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='ddalkkak_dev_v3' AND table_name='direct_invitation_bases'"))
 if exists:
  assert state.exists() and json.loads(state.read_text()).get('sha256')==digest,'Unknown direct invitation migration; refusing replay'
  status='ALREADY_APPLIED'
 else:
  assert int(m.must_sql("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='ddalkkak_dev_v3'"))==62
  m.must_sql(p.read_text(),database=db);state.write_text(json.dumps({'status':'APPLIED','database':db,'sha256':digest},indent=2));state.chmod(0o600);status='APPLIED'
 assert before=={n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in names}
 assert int(m.must_sql("SELECT COUNT(*) FROM information_schema.triggers WHERE trigger_schema='ddalkkak_dev_v3' AND trigger_name IN ('direct_basis_no_update','direct_basis_no_delete')"))==2
 out={'status':status,'database':db,'tables':63,'added_tables':['direct_invitation_bases'],'legacy_database_modified':False,'legacy_row_counts_preserved':True,'sha256':digest}
 (P/'docs/implementation/12_direct_invitation/DB_추가적용.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(json.dumps(out,ensure_ascii=False))
if __name__=='__main__':main()
