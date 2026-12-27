"""Create a separate current-design development database; never migrate/reset the legacy data DB."""
from pathlib import Path
import json,hashlib,sys,re
from mysql_local import LocalMySQL
P=Path(__file__).resolve().parents[1]

def main():
    m=LocalMySQL()
    if not m.running():raise RuntimeError('Start the project MySQL server first: python3 scripts/dev.py db-start')
    name='ddalkkak_dev_v3'
    if name==m.database:raise RuntimeError('The v3 DB must differ from the legacy configured DB')
    def old_counts():
        names=m.must_sql('SELECT table_name FROM information_schema.tables WHERE table_schema='+m.quote(m.database)+' ORDER BY table_name').splitlines()
        assert all(re.fullmatch(r'[a-z0-9_]+',n) for n in names)
        return {n:int(m.must_sql('SELECT COUNT(*) FROM `'+n+'`',database=m.database)) for n in names}
    before=old_counts()
    inputs=[P/'docs/service-design-v3/DB'/n for n in ['01_schema_mysql84.sql','03_immutability.sql']]
    inputs.append(P/'docs/implementation/02_profile/기술_기준데이터.sql')
    hashes={str(p.relative_to(P)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    state=P/'.tools/mysql-local/v3-schema.json'
    expected={t['table'] for t in json.loads((P/'docs/service-design-v3/DB/테이블_사전.json').read_text())['tables'] if t['table']!='direct_invitation_bases'}
    current=set(m.must_sql('SELECT table_name FROM information_schema.tables WHERE table_schema='+m.quote(name)).splitlines())
    if current:
        if current not in (expected,expected|{'direct_invitation_bases'}) or not state.exists() or json.loads(state.read_text()).get('input_hashes')!=hashes:
            raise RuntimeError('Existing/partial v3 schema differs; refusing to overwrite or replay schema SQL')
        status='ALREADY_PREPARED'
    else:
        m.must_sql('CREATE DATABASE IF NOT EXISTS `'+name+'` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci')
        state.write_text(json.dumps({'status':'BUILDING','database':name,'input_hashes':hashes},indent=2));state.chmod(0o600)
        for path in inputs:m.must_sql(path.read_text(),database=name)
        current=set(m.must_sql('SELECT table_name FROM information_schema.tables WHERE table_schema='+m.quote(name)).splitlines())
        assert current==expected
        state.write_text(json.dumps({'status':'PREPARED','database':name,'input_hashes':hashes},indent=2));state.chmod(0o600)
        status='PREPARED'
    from migrate_matching_v3 import main as migrate_matching
    migrate_matching()
    from migrate_review_v3 import main as migrate_review
    migrate_review()
    from migrate_change_v3 import main as migrate_change
    migrate_change()
    from migrate_delivery_v3 import main as migrate_delivery
    migrate_delivery()
    from migrate_direct_v3 import main as migrate_direct
    migrate_direct()
    current=set(m.must_sql('SELECT table_name FROM information_schema.tables WHERE table_schema='+m.quote(name)).splitlines())
    m.must_sql('GRANT SELECT,INSERT,UPDATE,DELETE ON `'+name+'`.* TO '+m.quote(m.user)+"@'127.0.0.1'")
    # Exercise the app account instead of relying on root's successful setup.
    count=int(m.must_sql('SELECT COUNT(*) FROM skills',database=name,app=True));assert count==12
    after=old_counts();assert before==after
    report={'status':status,'database':name,'tables':len(current),'skill_master_rows':count,'members':int(m.must_sql('SELECT COUNT(*) FROM members',database=name,app=True)), 'legacy_database':m.database,'legacy_tables_preserved':len(before),'legacy_row_counts_preserved':before==after,'legacy_data_replaced':False,'synthetic_profiles_imported':False,'application_privileges':['SELECT','INSERT','UPDATE','DELETE'],'run':'python3 scripts/dev.py java-v3','input_hashes':hashes}
    (P/'docs/implementation/02_profile/개발DB_연결결과.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':
    try:main()
    except Exception as e:
        # mysql_local cleans credentials from DB errors; no environment/credential dump.
        print(str(e),file=sys.stderr);raise SystemExit(1)
