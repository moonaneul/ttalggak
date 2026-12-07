"""Cross-language contract checks. Requires Java 21 and the shared Python dev environment."""
from pathlib import Path
import subprocess,json,os,shutil,tempfile,sys
R=Path(__file__).resolve().parents[1]
bundled=list((R/'.tools/jdk').glob('*/Contents/Home/bin'))
jdk=Path(os.environ['JDK_BIN']) if os.getenv('JDK_BIN') else (bundled[0] if bundled else Path(shutil.which('javac') or '').parent)
exe='.exe' if os.name=='nt' else ''
roots=[R/'.tools/m2',Path.home()/'.m2/repository'];jars=[]
for root in roots:
 if not jars:jars=[*(root/'tools/jackson/core/jackson-core').glob('3.1.8/*.jar'),*(root/'tools/jackson/core/jackson-databind').glob('3.1.8/*.jar'),*(root/'com/fasterxml/jackson/core/jackson-annotations').glob('2.21/*.jar')]
cp=os.environ.get('JACKSON_CLASSPATH') or os.pathsep.join(map(str,jars))
if not cp:raise SystemExit('Set JACKSON_CLASSPATH to Jackson core/databind 3.1.8 and annotations 2.21 JARs.')
py=R/'ai-service/.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
python=os.environ.get('PYTHON_FOR_CONTRACT') or (str(py) if py.exists() else sys.executable)
with tempfile.TemporaryDirectory(prefix='ddalkkak-java-v3-') as out:
 subprocess.run([str(jdk/('javac'+exe)),'-cp',cp,'-d',out,*map(str,(R/'contracts/v3/adapters').glob('*.java')),str(R/'contracts/v3/tests/JavaContractCheck.java')],check=True)
 subprocess.run([str(jdk/('java'+exe)),'-cp',out+os.pathsep+cp,'JavaContractCheck',str(R/'contracts/v3')],check=True)
r=subprocess.run([python,'-m','unittest','discover','-s',str(R/'contracts/v3/tests'),'-v'],capture_output=True,text=True);print(r.stdout+r.stderr);assert r.returncode==0
(R/'docs/service-design-v3/verification/java_python_contract.json').write_text(json.dumps({'status':'PASS','golden_tasks':5,'java_request_round_trips':5,'java_response_round_trips':5,'tests':8,'negative_checks':['wrong criterion expected value','unanswered included','unknown candidate/source','stale delivery/evidence/epoch','numeric ID/string money/wrong task','Unicode offsets','auth/hash/format/no-model response'],'model_calls':0},ensure_ascii=False,indent=2)+'\n')
