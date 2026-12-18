"""Read-only checks for two Work D HTTP extensions. Does not run the server."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re

HOME = Path(__file__).resolve().parents[1]
PATCH = HOME / "docs/local-api/service.patch.json"
ROUTE = "/api/v1/developer-profile-versions"
MODEL = "DeliveryCorrectionView"
CODE = "correctionId"
LONG_MAX = 2**63 - 1


def require(ok, label):
    if not ok:
        raise ValueError(label)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def overlay(original, operations):
    """RFC 6902 subset. Reject replacement, extra operations and pre-existing keys."""
    expected = {"/paths/" + ROUTE.replace("/", "~1"),
                f"/components/schemas/{MODEL}/properties/{CODE}"}
    merged = copy.deepcopy(original)
    for operation in operations:
        require(set(operation) == {"op", "path", "value"} and operation["op"] == "add",
                "only the two add operations are supported")
        pointer = operation["path"]
        require(pointer in expected, "unexpected or repeated path: " + pointer)
        expected.remove(pointer)
        names = [key.replace("~1", "/").replace("~0", "~") for key in pointer.split("/")[1:]]
        target = merged
        for name in names[:-1]:
            target = target[name]
        require(names[-1] not in target, "already in base spec, review patch: " + pointer)
        target[names[-1]] = operation["value"]
    require(not expected, "missing operation")
    return merged


def sources(root):
    java = root / "backend-java/src/main/java/com/ssafy/scope"
    ui = root / "frontend-vue/src/team"

    def check(path, *parts):
        source = re.sub(r"\s+", "", path.read_text(encoding="utf-8-sig"))
        for part in parts:
            require(re.sub(r"\s+", "", part) in source, f"{path.name}: missing {part}")

    check(java / "profile/ProfileController.java",
          '@RequestMapping("/api/v1")', '@GetMapping("/developer-profile-versions")',
          "ApiResponse<java.util.List<VisibleVersion>> versions(@RequestParam java.util.List<Long> ids,",
          "return ApiResponse.of(service.publicVersions(ids),r)")
    check(java / "profile/ProfileService.java",
          'if (!m.accountType().equals("USER")) throw new ApiException(403',
          '!(m.status().equals("ACTIVE") || m.status().equals("RESTRICTED"))',
          "List<VisibleVersion> publicVersions(List<Long> ids) { user(false);",
          "ids==null || ids.isEmpty() || ids.size()>6 || ids.stream().anyMatch(id -> id==null || id<=0)",
          "return profiles.visibleVersions(ids)")
    check(java / "profile/ProfileMapper.java",
          "SELECT CAST(p.member_id AS CHAR) AS member_id, p.row_version",
          "WHERE m.account_type='USER' AND m.status='ACTIVE' AND p.is_public=1 "
          "AND p.matching_opt_in=1 AND p.is_restricted=0 AND p.member_id IN",
          'List<ProfileDtos.VisibleVersion> visibleVersions(@Param("ids") List<Long> ids)')
    check(java / "profile/ProfileDtos.java", "record VisibleVersion(String memberId,long rowVersion)")
    check(java / "common/ApiResponse.java", "record ApiResponse<T>(T data, Meta meta)",
          "record Meta(String requestId)")
    check(java / "agreement/DeliveryDtos.java",
          "record CorrectionView(String correctionId,String criterionId,String workRequestId,",
          "List<CorrectionView> corrections")
    check(java / "agreement/DeliveryService.java", "new CorrectionView(str(c.id()),str(c.criterionId()),")
    check(ui / "recommendations/profileUpdates.ts", "request<{memberId:string;rowVersion:number}[]>",
          "requested.join(',')", "'/developer-profile-versions?ids=' + snapshot",
          "row => [row.memberId, row.rowVersion]")
    check(ui / "change-api.ts", "DeliveryCorrection & { correctionId: string;")
    check(ui / "ReviewPanel.vue", "/^[1-9][0-9]{0,18}$/.test(fix.correctionId)",
          "'delivery-' + delivery.deliveryId + '-correction-' + fix.correctionId")


def check_document(spec):
    require(spec["openapi"].startswith("3.1."), "expected OpenAPI 3.1")
    schemas = spec["components"]["schemas"]
    operation_ids = [op["operationId"] for path in spec["paths"].values() for op in path.values()]
    require(len(operation_ids) == len(set(operation_ids)), "duplicate operationId")
    require(set(spec["paths"][ROUTE]) == {"get"}, "read-only endpoint")
    op = spec["paths"][ROUTE]["get"]
    require(op["security"] == [{"SessionCookie": []}, {"JwtBearer": []}] and
            {"SessionCookie", "JwtBearer"} <= spec["components"]["securitySchemes"].keys(), "security")
    require(op["x-requirements"] == ["FR-02", "FR-28"] and "requestBody" not in op, "scope")
    param, = op["parameters"]
    require(param["name"] == "ids" and param["in"] == "query" and param["required"] is True
            and param["style"] == "form" and param["explode"] is False, "ids query encoding")
    query = param["schema"]
    require(query == {"type": "array", "minItems": 1, "maxItems": 6,
                      "items": {"type": "integer", "format": "int64", "minimum": 1,
                                "maximum": LONG_MAX}}, "invalid ids schema")
    require(set(op["responses"]) == {"200", "400", "401", "403"}, "response codes")
    responses = {k: v["content"]["application/json"]["schema"] for k, v in op["responses"].items()}
    require("ErrorEnvelope" in schemas and all(responses[k] == {"$ref": "#/components/schemas/ErrorEnvelope"}
            for k in ("400", "401", "403")), "error references")
    page = responses["200"]
    data = page["properties"]["data"]
    ident = {"type": "string", "pattern": "^[1-9][0-9]{0,18}$"}
    require(data["type"] == "array" and data["maxItems"] == 6, "response count")
    require(data["items"]["properties"] == {"memberId": ident,
            "rowVersion": {"type": "integer", "format": "int64", "minimum": 0}}, "visible fields")
    require(page["properties"]["meta"]["properties"] == {"requestId": {"type": "string"}} and
            set(page["properties"]) == {"data", "meta"}, "envelope fields")
    require(schemas["DeliveryView"]["properties"]["corrections"]["items"] ==
            {"$ref": "#/components/schemas/" + MODEL}, "corrections link")
    correction = schemas[MODEL]
    field = correction["properties"][CODE].copy()
    field.pop("description", None)
    require(field == ident and CODE not in correction["required"], "optional string correctionId")
    for obj in (page, page["properties"]["meta"], data["items"], correction):
        required = set(obj["properties"]) - ({CODE} if obj is correction else set())
        require(obj["type"] == "object" and obj["additionalProperties"] is False and
                set(obj["required"]) == required, "missing or extra fields allowed")
    return query, page, correction, len(operation_ids)


def accepts(schema, value):
    """Offline fixture checks, limited to the keywords used in these three schemas."""
    if "anyOf" in schema:
        return any(accepts(choice, value) for choice in schema["anyOf"])
    kind = schema["type"]
    if kind == "null":
        return value is None
    if kind == "integer":
        return type(value) is int and schema.get("minimum", -float("inf")) <= value <= schema.get("maximum", float("inf"))
    if kind == "string":
        return (isinstance(value, str) and schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", float("inf"))
                and ("pattern" not in schema or re.fullmatch(schema["pattern"], value) is not None))
    if kind == "array":
        return (isinstance(value, list) and schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", float("inf"))
                and all(accepts(schema["items"], v) for v in value))
    require(kind == "object" and schema["additionalProperties"] is False, "unsupported schema")
    props = schema["properties"]
    return (isinstance(value, dict) and set(schema["required"]) <= value.keys() <= props.keys()
            and all(accepts(props[key], v) for key, v in value.items()))


def test_examples(query, page, fix, original_fix):
    row = {"memberId": "17", "rowVersion": 1}
    def result(*rows):
        return {"data": list(rows), "meta": {"requestId": "synthetic"}}
    old = dict(criterionId="1", workRequestId="2", previousDeliveryId="3", originInspectionId="4",
               observedSequence=1, observedProblem="수량 누락", correctionText="수량 표시",
               verificationText="화면 확인", artifactId=None)
    new = dict(old, correctionId="5")
    suites = [
        (query, [[1], [1, 2, 3, 4, 5, LONG_MAX]], [[], [0], [-1], ["1"], [True], [1]*7, [LONG_MAX+1]]),
        (page, [result(), result(row)], [result(*([row]*7)), result(dict(row, bio="private")),
          result(dict(row, memberId=17)), result(dict(row, rowVersion=-1)), result({"memberId": "1"})]),
        (original_fix, [old], [new]),
        (fix, [old, new], [dict(old, correctionId=x) for x in (None, 0, "0", "-1", "01", "1"*20)]
          + [dict(new, unknown=True)]),
    ]
    count = 0
    for schema, valid, invalid in suites:
        for expected, values in [(True, valid), (False, invalid)]:
            for value in values:
                count += 1
                require(accepts(schema, value) == expected, f"fixture {count}")
    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, default=HOME, help="integrated project directory")
    parser.add_argument("--full-schema", action="store_true", help="also run openapi-spec-validator")
    args = parser.parse_args()
    root = args.project.resolve()
    base_file = root / "docs/service-design-v3/API/openapi.json"
    raw = base_file.read_bytes()
    original = json.loads(raw, object_pairs_hook=unique)
    patch = json.loads(PATCH.read_bytes(), object_pairs_hook=unique)
    spec = overlay(original, patch)
    sources(root)
    query, page, correction, total = check_document(spec)
    cases = test_examples(query, page, correction, original["components"]["schemas"][MODEL])
    if args.full_schema:
        from openapi_spec_validator import validate
        validate(spec)
    require(raw == base_file.read_bytes(), "base changed during check")
    print(json.dumps(dict(status="PASS", base_sha256=hashlib.sha256(raw).hexdigest(),
                          operations=total, patch_adds=len(patch), fixtures=cases,
                          external_openapi_validation=args.full_schema), ensure_ascii=False))


if __name__ == "__main__":
    main()
