"""Fitness checks for the deployed Java, Vue and Python module boundaries."""
import ast
from collections import defaultdict
import re
from pathlib import Path

from common import git, read_json
from context import SECRET

JAVA = Path('project/backend-java/src/main/java')
VUE = Path('project/frontend-vue/src')
AI = Path('project/ai-service/app')
PREVIEW = Path('project/ai-preview')
RULES = 'specs/architecture-rules.json'
BASELINE = 'specs/architecture-baseline.json'
JAVA_LEXEMES = re.compile(r'"""[\s\S]*?"""|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|/\*[\s\S]*?\*/|//[^\n]*')
JAVA_TYPE = re.compile(r'\b(?:class|interface|record|enum)\s+([A-Z]\w*)')
JS_IMPORT = re.compile(r'(?:\bfrom\s*|\bimport\s*(?:\(\s*)?|\brequire\s*\(\s*)[\'\"]([^\'\"]+)[\'\"]')
DB_MODULES = {'mysql', 'pymysql', 'sqlalchemy', 'sqlite3', 'psycopg', 'psycopg2', 'mysqldb', 'asyncmy', 'aiomysql'}


def java_code(text):
    return JAVA_LEXEMES.sub(lambda hit: re.sub(r'[^\n]', ' ', hit[0]), text)


def line_at(source, offset):
    return source.count('\n', 0, offset) + 1


def group_cycles(graph):
    """Report strongly connected components, irrespective of traversal order."""
    visited = set()
    finished = []

    def order(node):
        if node in visited:
            return
        visited.add(node)
        for dependency in graph[node]:
            order(dependency)
        finished.append(node)

    for node in graph:
        order(node)
    back = {node: set() for node in graph}
    for node, dependencies in graph.items():
        for dependency in dependencies:
            back[dependency].add(node)
    visited.clear()
    for first in reversed(finished):
        cluster = set()
        stack = [first]
        while stack:
            node = stack.pop()
            if node not in visited:
                visited.add(node)
                cluster.add(node)
                stack.extend(back[node])
        if len(cluster) > 1:
            yield sorted(cluster)


def java_role(path, code):
    if re.search(r'@(?:RestController|Controller)\b', code) or path.stem.endswith('Controller'):
        return 'controller'
    if '@Mapper' in code or path.stem.endswith('Mapper'):
        return 'mapper'
    if path.stem.endswith(('Service', 'Worker', 'Client')):
        return 'service'
    return 'other'


def scan_java(files, add, config):
    indexed = {}
    names = defaultdict(set)
    for path, source in files.items():
        code = java_code(source)
        match = re.search(r'\bpackage\s+([\w.]+)\s*;', code)
        if not match:
            continue
        package = match[1]
        for declaration in JAVA_TYPE.finditer(code):
            if declaration[1] == path.stem:
                qualified = f'{package}.{path.stem}'
                indexed[qualified] = (path, code, source, package, java_role(path, code))
                names[path.stem].add(qualified)
                break
    graph = {name: set() for name in indexed}
    for name, (path, code, source, package, role) in indexed.items():
        imports = re.findall(r'\bimport\s+(?:static\s+)?([\w.*]+)\s*;', code)
        imported = {i.rsplit('.', 1)[-1]: i for i in imports if i in indexed}
        wildcards = {i[:-2] for i in imports if i.endswith('.*')}
        for token in re.finditer(r'\b[A-Z]\w*\b', code):
            simple = token[0]
            choices = names.get(simple, set())
            local = f'{package}.{simple}'
            resolved = imported.get(simple) or (local if local in choices else None)
            if not resolved:
                possible = [c for c in choices if c.rsplit('.', 1)[0] in wildcards]
                resolved = possible[0] if len(possible) == 1 else None
            if not resolved or resolved == name or resolved in graph[name]:
                continue
            graph[name].add(resolved)
            other_role = indexed[resolved][4]
            if ((role == 'controller' and other_role == 'mapper') or
                    (role == 'mapper' and other_role in {'controller','service'}) or
                    (role == 'service' and other_role == 'controller')):
                add('ARCH-01', path, line_at(code, token.start()), f'{role} → {resolved}', 'boundary')
        if role == 'controller':
            for m in re.finditer(r'\b(JdbcTemplate|SqlSession(?:Template)?|EntityManager|DriverManager|DataSource)\b|@(?:Select|Insert|Update|Delete)\b', code):
                add('ARCH-01', path, line_at(code, m.start()), 'controller persistence: '+m[0], 'critical')
            for m in re.finditer(r'\b(?:HttpClient|RestClient|WebClient|RestTemplate)\b', code):
                add('ARCH-11', path, line_at(code, m.start()), 'controller transport: '+m[0], 'boundary')
        if path.stem.endswith('Client'):
            for m in re.finditer(r'@Transactional\b|\b(?:JdbcTemplate|SqlSession|DataSource)\b', code):
                add('ARCH-12', path, line_at(code, m.start()), 'transport has persistence/transaction: '+m[0], 'critical')
        if path.stem.endswith('Worker') and re.search(r'\bclass\s+\w+', code):
            top = re.search(r'@Transactional\b[\s\S]{0,180}?\bclass\b', code)
            if top and re.search(r'\b(HttpClient|\w+AiClient|\w+ModelClient)\b', code):
                add('ARCH-12', path, line_at(code, top.start()), 'worker class transaction and model transport', 'boundary')
        if len(source.splitlines()) > config['thresholds']['java_lines'] or max(map(len, source.splitlines()), default=0) > config['thresholds']['java_line_width']:
            add('ARCH-08', path, 1, 'large Java file or dense line', 'advisory')
    packages = {entry[3]:set() for entry in indexed.values()}
    for name, deps in graph.items():
        package = indexed[name][3]
        packages[package].update(indexed[x][3] for x in deps if indexed[x][3] != package)
    for cluster in group_cycles(packages):
        module = next(entry[0] for entry in indexed.values() if entry[3] == cluster[0])
        add('ARCH-02', module, 1, 'Java packages: '+', '.join(cluster), 'boundary')
    return {'types':len(indexed), 'type_edges':sum(map(len,graph.values())),
            'packages':{name:sorted(deps) for name,deps in packages.items()}}


def resolve_vue(path, spec, available):
    if not spec.startswith('.'):
        return None
    import posixpath
    base = Path(posixpath.normpath((path.parent / spec).as_posix()))
    candidates = [base, *(Path(str(base)+ext) for ext in ('.ts','.js','.vue')), base/'index.ts']
    return next((item for item in candidates if item in available),None)


def scan_vue(files, add, config):
    graph = {path:set() for path in files}
    for path, text in files.items():
        # In SFCs, inspect only script blocks to avoid prose in the template.
        code = text if path.suffix != '.vue' else '\n'.join(
            '\n'*line_at(text, match.start(1)) + match[1]
            for match in re.finditer(r'<script\b[^>]*>([\s\S]*?)</script>', text))
        team = (VUE/'team') in path.parents
        # Keep source line positions stable for the common one-script SFC.
        if path.suffix == '.vue':
            match = re.search(r'<script\b[^>]*>([\s\S]*?)</script>',text)
            if match:
                code = '\n'*(line_at(text,match.start(1))-1)+match[1]
        code = JAVA_LEXEMES.sub(lambda match: re.sub(r'[^\n]', ' ', match[0])
                              if match[0].startswith(('//','/*')) else match[0], code)
        for hit in JS_IMPORT.finditer(code):
            spec = hit[1]
            dep = resolve_vue(path,spec,files)
            if dep:
                graph[path].add(dep)
            dep_parts = dep.parts if dep else tuple(spec.split('/'))
            mock = {'demo','mock','mocks','fixture','fixtures','sample'} & set(dep_parts)
            if team and mock:
                add('ARCH-06',path,line_at(code,hit.start()),'team import: '+spec,'critical')
        if team and not path.stem.endswith(('-api','api-client')):
            for m in re.finditer(r'(?<![\w.])fetch\s*\(|\baxios\s*\.',code):
                add('ARCH-04',path,line_at(code,m.start()),'direct HTTP outside API client','boundary')
        if team:
            for m in re.finditer(r'\b(?:fetch|axios\.(?:get|post|put|delete|request))\s*\(\s*[\'\"]https?://',code):
                add('ARCH-11',path,line_at(code,m.start()),'browser external HTTP endpoint','critical')
            for m in re.finditer(r'(?:localStorage|sessionStorage)\.setItem\s*\(\s*[\'\"][^\'\"]*(?:token|secret|credential|password)[^\'\"]*[\'\"]',code,re.I):
                add('ARCH-09',path,line_at(code,m.start()),'browser credential persistence','critical')
        if path.suffix == '.vue' and len(text.splitlines()) > config['thresholds']['vue_lines']:
            add('ARCH-08',path,1,'large Vue SFC','advisory')
    for cluster in group_cycles(graph):
        add('ARCH-02',cluster[0],1,'Vue modules: '+', '.join(map(str,cluster)),'boundary')
    return {'modules':len(files),'module_edges':sum(map(len,graph.values()))}


def scan_ai(files, preview_modules, add, config):
    graph = {path:set() for path in files}
    indexed = {p.stem:p for p in files}
    for path, text in files.items():
        try:
            tree = ast.parse(text, filename=path.as_posix())
        except SyntaxError as exc:
            add('ARCH-05',path,exc.lineno or 1,'could not parse Python module','critical')
            continue
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                modules = [item.name for item in node.names]
            elif isinstance(node,ast.ImportFrom):
                modules = [node.module] if node.module else [item.name for item in node.names]
            else:
                modules = []
            for module in modules:
                first = module.split('.')[0]
                if first.lower() in DB_MODULES:
                    add('ARCH-03',path,node.lineno,'AI DB driver: '+first,'critical')
                if module.startswith('app.') and module.split('.')[1] in indexed:
                    dependency=indexed[module.split('.')[1]]
                    if dependency != path:
                        graph[path].add(dependency)
                if isinstance(node,ast.ImportFrom) and node.level and first in indexed and indexed[first]!=path:
                    graph[path].add(indexed[first])
                if first in preview_modules or first in {'ai_preview','ai-preview'}:
                    add('ARCH-06',path,node.lineno,'runtime imports preview library: '+first,'boundary')
            if (isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in {'execute','executemany'}
                    and node.args and isinstance(node.args[0],ast.Constant) and isinstance(node.args[0].value,str)
                    and re.match(r'\s*(INSERT|UPDATE|DELETE|ALTER|DROP|TRUNCATE|REPLACE)\b',node.args[0].value,re.I)):
                add('ARCH-03',path,node.lineno,'AI writes SQL','critical')
            if isinstance(node,ast.Call) and path.stem not in config['provider_modules']:
                name = node.func.id if isinstance(node.func,ast.Name) else node.func.attr if isinstance(node.func,ast.Attribute) else ''
                if name in {'urlopen','ask_local_json','ask_openai_json'}:
                    add('ARCH-05',path,node.lineno,'model transport outside provider: '+name,'boundary')
        if len(text.splitlines())>config['thresholds']['python_lines']:
            add('ARCH-08',path,1,'large Python module','advisory')
    for cluster in group_cycles(graph):
        add('ARCH-02',cluster[0],1,'Python modules: '+', '.join(map(str,cluster)),'boundary')
    return {'modules':len(files),'module_edges':sum(map(len,graph.values()))}


def evaluate(repo, *, use_baseline=True):
    config = read_json(repo/RULES)
    findings = {}

    def add(rule, path, line, detail, severity):
        name = path.as_posix()
        key = f'{rule}|{name}|{detail}'
        findings.setdefault(key, {'id':key,'rule':rule,'path':name,'line':line,'detail':detail,'severity':severity})

    def sources(base, extensions):
        return {p.relative_to(repo):p.read_text(encoding='utf-8-sig') for p in sorted((repo/base).rglob('*'))
                if p.is_file() and p.suffix in extensions and '__pycache__' not in p.parts}

    java=sources(JAVA,{'.java'})
    vue=sources(VUE,{'.vue','.ts','.js'})
    ai=sources(AI,{'.py'})
    preview={p.stem for p in (repo/PREVIEW).glob('*.py') if not p.stem.startswith(('test_','verify_','run_'))}
    modules={'java':scan_java(java,add,config),'vue':scan_vue(vue,add,config),'python':scan_ai(ai,preview,add,config)}
    for source in (java,vue,ai):
        for path,text in source.items():
            if SECRET.search(text.encode('utf-8')):
                add('ARCH-09',path,1,'credential signature (value suppressed)','critical')
    lock_path = repo/'project/contracts/v3/contract-lock.json'
    if lock_path.is_file():
        from common import digest
        for path, expected in read_json(lock_path)['sha256'].items():
            rel=Path('project/contracts/v3')/path
            if not (repo/rel).is_file() or digest((repo/rel).read_bytes())!=expected:
                add('ARCH-07',rel,1,'shared contract hash differs','critical')
    else:
        add('ARCH-07',lock_path.relative_to(repo),1,'shared contract lock missing','critical')
    base=read_json(repo/BASELINE) if use_baseline else {'entries':[]}
    prior={item['id']:item for item in base['entries']}
    baseline_invalid=(len(prior)!=len(base['entries']) or any(not item.get('review') or item['severity']=='critical' for item in prior.values()))
    for key,item in findings.items():
        exception=prior.get(key)
        same_risk=exception is not None and exception.get('severity')==item['severity']
        item['state']='EXISTING' if same_risk else 'NEW'
        item['blocks']=item['severity']=='critical' or (item['severity']=='boundary' and not same_risk)
        if same_risk:
            item['review']=exception.get('review')
    unknown_rules=sorted({item['rule'] for item in findings.values()}-config['rules'].keys())
    return {'head':git(repo,'rev-parse','HEAD',check=False) or None,
            'rules':config['rules'],'modules':modules,'baseline_basis':base.get('basis'),
            'findings':sorted(findings.values(),key=lambda item:item['id']),
            'resolved':sorted(set(prior)-findings.keys()), 'unknown_rules':unknown_rules,
            'manual':config['manual'],
            'baseline_invalid':baseline_invalid, 'passed':bool(java and vue and ai) and not baseline_invalid and not unknown_rules and not any(x['blocks'] for x in findings.values())}
