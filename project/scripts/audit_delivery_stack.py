"""Collect technology evidence from a pinned local Git tree without running code."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], timeout=12)


TECH = {
    "Vue": {"dependency": "vue", "code": re.compile(r"from ['\"]vue['\"]|<script setup")},
    "Spring Boot": {"dependency": "org.springframework.boot", "code": re.compile(r"@SpringBootApplication|@RestController")},
    "MyBatis": {"dependency": "org.mybatis", "code": re.compile(r"@Mapper\b|org\.apache\.ibatis\.annotations")},
    "MySQL": {"dependency": "mysql-connector-j", "code": re.compile(r"CREATE TABLE|jdbc:mysql:")},
}


def audit(root, revision):
    commit = git(root, "rev-parse", "--verify", revision + "^{commit}").decode().strip()
    paths = git(root, "ls-tree", "-r", "--name-only", "-z", commit).decode().rstrip("\0").split("\0")
    result = {name: {"dependency": [], "configuration": [], "source_usage": [], "test_source": []} for name in TECH}
    for path in paths:
        if not path.startswith(("project/frontend-vue/", "project/backend-java/", "project/docs/service-design-v3/DB/")):
            continue
        filename = Path(path).name
        if filename not in {"package.json", "pom.xml", "application-db.properties"} and not (
                filename.endswith(".sql") or
                re.search(r"/(?:src/main|src/test|src/(?:review|team)|tests)/.*\.(?:java|vue|ts|mjs)$", path)):
            continue
        object_name = f"{commit}:{path}"
        if int(git(root, "cat-file", "-s", object_name)) > 240_000:
            continue
        text = git(root, "show", object_name).decode("utf-8")
        if filename == "package.json":
            deps = (json.loads(text).get("dependencies") or {})
            if "vue" in deps:
                result["Vue"]["dependency"].append({"path": path, "version": deps["vue"]})
            continue
        if filename == "pom.xml":
            for item in ET.fromstring(text).iter():
                if not item.tag.endswith("dependency"):
                    continue
                values = {child.tag.split("}")[-1]: child.text for child in item}
                for name, spec in TECH.items():
                    if spec["dependency"] in (values.get("groupId", ""), values.get("artifactId", "")):
                        result[name]["dependency"].append({"path": path, "version": values.get("version")})
            continue
        for name, spec in TECH.items():
            bucket = ("test_source" if "/src/test/" in path or "/tests/" in path else
                      "configuration" if filename.endswith((".properties", ".sql")) else "source_usage")
            match = spec["code"].search(text)
            if match and len(result[name][bucket]) < 5:
                result[name][bucket].append({"path": path, "line": text.count("\n", 0, match.start()) + 1})
    for proof in result.values():
        proof.update(executed_tests="refer_to_verified_runner_report", production_runtime="unverified")
    return {"revision": commit, "scope": "tracked project paths", "technologies": result}


def relate_requirement(report, requirement, generate):
    """Associate a requirement with indexed signals, without sending source code."""
    if not 1 <= len(requirement.strip()) <= 600:
        raise ValueError("Invalid requirement length")
    passages = []
    for tech, groups in report["technologies"].items():
        for level in ("dependency", "configuration", "source_usage", "test_source"):
            passages.extend({"tech": tech, "level": level, **item} for item in groups[level][:3])
    schema = {"type": "object", "properties": {
        "refs": {"type": "array", "items": {"type": "integer", "minimum": 1, "maximum": len(passages)}, "maxItems": 5},
    }, "required": ["refs"], "additionalProperties": False}
    result = generate({"requirement": requirement, "evidence": [
        {"ref": i, **part} for i, part in enumerate(passages, 1)]}, schema,
        "Select only evidence references associated with the requested technology. Names and paths are signals; "
        "they cannot prove deployment, acceptance or test execution. Return an empty list if insufficient.")
    refs = result["refs"]
    if (set(result) != {"refs"} or not isinstance(refs, list) or len(refs) > 5 or
            any(type(i) is not int or not 1 <= i <= len(passages) for i in refs) or len(refs) != len(set(refs))):
        raise ValueError("Model cited unavailable evidence")
    return {"status": "candidate" if refs else "insufficient_evidence",
            "references": [passages[i - 1] for i in refs],
            "execution": "unverified_by_static_analysis"}


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("repository", type=Path)
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--requirement", help="Use a configured local model to relate an agreed requirement to paths.")
    args = parser.parse_args()
    report = audit(args.repository, args.revision)
    if args.requirement:
        sys.path.insert(0, str(args.repository / "project/ai-preview"))
        from pipeline import ask_local_json
        port = int(os.environ["AI_LOCAL_MODEL_PORT"])
        token = os.environ["AI_LOCAL_MODEL_TOKEN"]
        report["requirement_relation"] = relate_requirement(
            report, args.requirement,
            lambda payload, schema, instructions: ask_local_json(
                payload, schema, instructions, port, max_tokens=90, timeout=15, token=token),
        )
    print(json.dumps(report, ensure_ascii=False, indent=2))
