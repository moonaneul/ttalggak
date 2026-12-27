"""Populate an isolated local 딸깍 development stack through its normal Java API."""
import argparse
import http.cookiejar
import json
import os
import secrets
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPCookieProcessor, ProxyHandler, Request, build_opener

PROJECT = Path(__file__).resolve().parents[1]
CATALOG = PROJECT / "docs/service-design-v3/verification/demo_catalog.json"
RUNS = PROJECT / "storage/demo-seed"
KST = timezone(timedelta(hours=9))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, *args):
        return None


class ApiError(RuntimeError):
    def __init__(self, method, path, status, code):
        super().__init__(f"{method} {path}: HTTP {status} {code}")
        self.status = status
        self.code = code


class Browser:
    def __init__(self, base):
        self.base = base
        self.http = build_opener(ProxyHandler({}), NoRedirect(), HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf = {}

    def call(self, method, path, body=None, key=None, *, content_type="application/json", binary=False):
        headers = {}
        data = body
        if body is not None and not isinstance(body, bytes):
            data = json.dumps(body, ensure_ascii=False).encode()
        if data is not None:
            headers["Content-Type"] = content_type
        if method != "GET":
            headers.update(self.csrf)
        if key:
            headers["Idempotency-Key"] = key
        request = Request(self.base + "/api/v1" + path, data=data, headers=headers, method=method)
        try:
            with self.http.open(request, timeout=15) as response:
                return response.read() if binary else json.load(response)["data"]
        except HTTPError as ex:
            with ex:
                try:
                    code = json.load(ex).get("error", {}).get("code", "")
                except (ValueError, AttributeError):
                    code = ""
            raise ApiError(method, path, ex.code, code) from None

    def get(self, path, **options):
        return self.call("GET", path, **options)

    def refresh(self):
        value = self.get("/csrf")
        self.csrf = {value["headerName"]: value["token"]}


def save_receipt(path, value):
    temporary = path.with_suffix(".tmp")
    with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write("\n")
    # Windows readers can briefly block an atomic rename. Retry only the rename,
    # never replay the API operation or truncate the last complete receipt.
    for delay in (0.025, 0.05, 0.1, 0.2, 0.4):
        try:
            temporary.replace(path)
            return
        except PermissionError as error:
            if getattr(error, "winerror", None) not in (5, 32):
                raise
            time.sleep(delay)
    temporary.replace(path)


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


class Seed:
    def __init__(self, base, catalog, receipt, state):
        self.base = base
        self.catalog = catalog
        self.receipt = receipt
        self.state = state
        self.tag = state["tag"]
        self.now = datetime.fromisoformat(state["startedAt"])
        self.password = state["password"]
        self.browsers = {}
        self.results = state.get("results", {})

    def rebind(self):
        if self.state["baseUrl"] == self.base:
            return
        check("viewer" in self.state.get("accounts", {}),
              "저장된 시연 계정이 없어 다른 서버 주소에서 이어갈 수 없습니다.")
        # Confirm that the new local endpoint serves this batch before allowing writes.
        self.browser("viewer")
        self.state["baseUrl"] = self.base
        save_receipt(self.receipt, self.state)

    def login_id(self, alias):
        return f"demo_{self.tag}_{alias}"

    def account(self, alias, name, registration):
        previous = self.state["accounts"].get(alias)
        if previous is not None:
            return previous
        browser = Browser(self.base)
        nickname = f"{name} {self.tag}"
        browser.refresh()
        try:
            browser.call("POST", "/members", {
                "loginId": self.login_id(alias), "password": self.password, "nickname": nickname,
                "termsVersion": registration["terms"]["version"], "privacyVersion": registration["privacy"]["version"],
            })
        except ApiError as ex:
            if (ex.status, ex.code) != (409, "ACCOUNT_CONFLICT"):
                raise
        return self.sign_in(alias, browser, nickname)

    def sign_in(self, alias, browser, nickname):
        login_id = self.login_id(alias)
        browser.call("POST", "/sessions", {"loginId": login_id, "password": self.password})
        browser.refresh()
        member = browser.get("/members/me")
        previous = self.state["accounts"].get(alias)
        check(member["nickname"] == nickname, f"기존 계정과 충돌했습니다. {alias}")
        check(previous is None or member["memberId"] == previous["memberId"], f"기존 적재 기록의 계정 ID가 다릅니다. {alias}")
        self.browsers[alias] = browser
        return {"loginId": login_id, "nickname": member["nickname"], "memberId": member["memberId"]}

    def browser(self, alias):
        if alias not in self.browsers:
            browser = Browser(self.base)
            browser.refresh()
            self.sign_in(alias, browser, self.state["accounts"][alias]["nickname"])
        return self.browsers[alias]

    def step(self, key, actor, method, path, body=None, **options):
        if key not in self.results:
            request_id = str(uuid.uuid5(uuid.NAMESPACE_URL, self.tag + "/" + key))
            self.results[key] = self.browser(actor).call(method, path, body, request_id if method != "GET" else None, **options)
            save_receipt(self.receipt, self.state)
        return self.results[key]

    def date(self, days):
        return (self.now.astimezone(KST).date() + timedelta(days=days)).isoformat()

    def expires(self, days):
        return (self.now + timedelta(days=days)).isoformat()

    def draft(self, key, actor, title, brief, items, amount, complete_in_days=None):
        return self.step(key + "/draft", actor, "POST", "/drafts", {
            "title": f"[시연 {self.tag}] {title}", "brief": brief,
            "items": items,
            "budgetMode": "NEGOTIABLE" if amount is None else "AMOUNT", "budgetAmountWon": amount,
            "deadlineMode": "NEGOTIABLE" if complete_in_days is None else "DATE",
            "desiredCompletionDate": self.date(complete_in_days) if complete_in_days is not None else None,
        })

    def profiles(self, consent, skills):
        for alias, developer in self.catalog["developers"].items():
            status = developer["status"]
            fields = {
                "headline": developer["headline"], "bio": f"[합성 시연 · {developer['career']}] {developer['bio']}",
                "field": developer["field"],
                "skills": [{"skillId": skills[code]} for code in developer["skills"]],
                "matchingOptIn": status not in ("PRIVATE", "OPT_OUT"),
                "availableForNewWork": status != "BUSY", "consentVersion": consent,
            }
            profile = self.step(f"{alias}/profile", alias, "PUT", "/members/me/profile", {
                **fields, "isPublic": False, "expectedRowVersion": 0,
            })
            version = profile["rowVersion"]
            for index, experience in enumerate(developer["experiences"], start=1):
                saved = self.step(f"{alias}/experience/{index}", alias, "POST", "/members/me/experiences", {
                    **experience, "expectedVersion": version,
                })
                version = saved["profileRowVersion"]
            if status != "PRIVATE" and not profile["isPublic"]:
                self.step(f"{alias}/profile-public", alias, "PUT", "/members/me/profile", {
                    **fields, "isPublic": True, "expectedRowVersion": version,
                })

    def publish(self, row):
        key, owner = row["key"], row["owner"]
        draft = self.draft(key, owner, row["title"], row["brief"], row["items"], row["budgetAmountWon"], row["completeInDays"])
        return self.step(key + "/publish", owner, "POST", "/postings", {
            "draftId": draft["draftId"], "expectedDraftVersion": draft["rowVersion"],
            "recruitDeadline": self.expires(row["recruitInDays"]), "confirmPublicContent": True,
        })

    def apply(self, key, actor, posting, amount, days, work, costs, discuss=False):
        return self.step(key, actor, "POST", f"/postings/{posting['postingId']}/applications", {
            "postingRevisionId": posting["postingRevisionId"], "quoteAmountWon": amount, "durationDays": days,
            "availableStartDate": self.date(2), "workPlan": work, "additionalCosts": costs,
            "answers": [
                {"itemId": item["itemId"], "state": "DISCUSS" if discuss and item["kind"] == "CONDITION" else "INCLUDED",
                 "text": item["text"]} for item in posting["items"] if item["state"] == "KNOWN"
            ],
        })

    def listings_with_applications(self, rows):
        postings = {row["key"]: self.publish(row) for row in rows}
        restaurant = postings["restaurant"]
        first = self.apply("restaurant/java", "java", restaurant, 1380000, 14,
                           "예약 경계 조건을 테스트하고 운영자 매뉴얼을 제공합니다.", "호스팅은 별도 협의합니다.")
        self.apply("restaurant/vue", "vue", restaurant, 1150000, 10,
                   "모바일 화면을 먼저 시연합니다. 운영 안내 형식은 협의합니다.", "알림 발송료는 별도입니다.", discuss=True)
        self.apply("restaurant/web", "web", restaurant, 920000, 18,
                   "화면 구현과 키보드 탐색을 점검합니다. 관리자 기능은 항목별 협의합니다.", "도메인 갱신비는 별도입니다.")
        self.apply("language/python", "python", postings["language"], 1250000, 16,
                   "시간대 중복 접수를 검증합니다.", "기본 기능 기준 별도 비용은 없습니다.")
        self.apply("workshop/react", "react", postings["workshop"], 950000, 15,
                   "수강 화면과 운영자 정원 변경 기능을 순차 제출합니다.", "호스팅은 별도 협의합니다.")
        for proposal in self.catalog["extraApplications"]:
            posting = proposal["posting"]
            alias = proposal["developer"]
            self.apply(f"{posting}/{alias}", alias, postings[posting], proposal["quoteAmountWon"], proposal["durationDays"],
                       proposal["workPlan"], proposal["additionalCosts"], discuss=proposal.get("discuss", False))
        condition = next(item for item in restaurant["items"] if item["state"] == "UNDECIDED")
        basis = {"postingRevisionId": first["postingRevisionId"], "applicationRevisionId": first["applicationRevisionId"]}
        question = self.step("restaurant/question", "shop", "POST", f"/applications/{first['applicationId']}/clarifications", {
            **basis, "expectedApplicationVersion": first["rowVersion"], "itemId": condition["itemId"],
            "question": "예약 전날에 문자 안내를 한 번 보낼 수 있나요?",
        })["thread"]
        self.step("restaurant/reply", "java", "POST", f"/clarifications/{question['threadId']}/replies", {
            **basis, "expectedVersion": question["rowVersion"], "expectedApplicationVersion": first["rowVersion"],
            "answer": "예약이 확정된 손님에게 예약 전날 한 번 안내할 수 있습니다.",
            "proposedTerm": "예약 확정자에게 전날 오후 6시에 알림을 한 번 발송합니다.",
            "additionalAmountWon": 80000, "additionalDays": 2,
        })
        return postings, first

    def marketplace(self):
        postings, first = self.listings_with_applications(self.catalog["postings"])
        selected = postings["selected"]
        candidate = self.apply("selected/app", "python", selected, 1120000, 12,
                               "희망 시간대 입력과 담당자 문의 목록을 연결합니다.", "별도 비용은 없습니다.")
        offer = self.step("selected/offer", "academy", "POST", f"/postings/{selected['postingId']}/selection-offers", {
            **{name: candidate[name] for name in ("applicationId", "applicationRevisionId", "postingRevisionId")},
            "expectedApplicationVersion": candidate["rowVersion"], "expectedPostingVersion": selected["rowVersion"],
            "expiresAt": self.expires(2),
        })
        canceled = postings["canceled"]
        self.step("canceled/cancel", "clinic", "POST", f"/postings/{canceled['postingId']}/cancel", {
            "expectedPostingVersion": canceled["rowVersion"], "basePostingRevisionId": canceled["postingRevisionId"],
        })
        support = self.bakery_support(postings["bakery"])
        return {"postings": {key: {"postingId": value["postingId"], "title": value["title"]} for key, value in postings.items()},
                "applicationWithReply": first["applicationId"], "pendingSelection": offer["offerId"],
                "pendingSupportInvitation": support["invitationId"]}

    def bakery_support(self, bakery):
        return self.step("bakery/support", "shop", "POST", f"/postings/{bakery['postingId']}/support-invitations", {
            "postingRevisionId": bakery["postingRevisionId"], "recipientId": self.state["accounts"]["web"]["memberId"],
            "message": "예약 픽업 시간을 안내하는 사이트입니다. 개발 일정을 제안해 주실 수 있나요?",
        })

    def project(self, row):
        key, owner, maker, title, feature, requirement, amount = row

        def write(label, actor, path, body, method="POST", **options):
            return self.step(f"{key}/{label}", actor, method, path, body, **options)

        items = [
            {"kind": "FEATURE", "audience": "CUSTOMER", "title": feature, "text": requirement, "state": "KNOWN"},
            {"kind": "CONDITION", "audience": "OWNER", "title": "운영 안내 인수",
             "text": "운영 안내를 문서로 전달합니다.", "state": "KNOWN"},
            {"kind": "CONDITION", "audience": "COMMON", "title": "자동 알림 범위", "text": "", "state": "UNDECIDED"},
            {"kind": "FEATURE", "audience": "CUSTOMER", "title": "온라인 결제",
             "text": "이번 제작 범위에서 제외합니다.", "state": "EXCLUDED"},
        ]
        draft = self.draft(key, owner, title, f"{feature} 기능과 제작 범위를 정리했습니다.", items, amount)
        invite = write("invite", owner, f"/drafts/{draft['draftId']}/direct-invitations", {
            "developerLoginId": self.login_id(maker), "expectedDraftVersion": draft["rowVersion"], "scopeHash": draft["scopeHash"],
            "expiresAt": self.expires(2),
        })
        result = {"client": owner, "developer": maker, "title": draft["title"], "invitationId": invite["invitationId"]}
        if key == "invited":
            return result

        accepted = write("accept", maker, f"/invitations/{invite['invitationId']}/accept", {"snapshotHash": invite["snapshotHash"]})
        space = accepted["workspaceId"]
        path = f"/workspaces/{space}"
        result["workspaceId"] = space

        def epoch(label):
            return self.step(f"{key}/{label}/epoch", owner, "GET", path)["stateEpoch"]

        contract = write("contract", owner, path + "/direct-contract-draft", {
            "expectedEpoch": epoch("contract"), "amountWon": amount, "durationDays": 14,
            "items": [{"draftItemId": item["itemId"], "text": item["text"] or "자동 알림은 최초 범위에 포함하지 않습니다.",
                       "scopeType": "INCLUDED" if item["state"] == "KNOWN" else "EXCLUDED"} for item in draft["items"]],
        }, "PUT")
        contract = write("terms", owner, path + f"/revisions/{contract['revisionId']}", {
            "expectedDraftVersion": contract["rowVersion"], "expectedEpoch": contract["stateEpoch"],
            "taxType": "INCLUDED", "startMode": "AGREED_START", "reviewDays": 3, "recheckDays": 2,
            "reviewStartRule": "SUBMISSION", "paymentClause": "검수 후 외부 지급 내역을 기록합니다.",
            "additionalCosts": "외부 서비스 이용료는 별도로 합의합니다.", "sourceCodeClause": "소스코드와 운영 안내를 전달합니다.",
            "defectSupportClause": "납품 오류는 30일 이내 수정합니다.", "cancellationClause": "진행 범위와 지급액을 합의합니다.",
            "criteria": [{"requirementId": item["requirementId"], "inspectorType": "CLIENT",
                          "method": "테스트 화면에서 기능을 실행하고 운영 안내를 확인합니다.",
                          "expectedResult": item["text"], "environmentNote": "합성 시연용 PC와 모바일"} for item in contract["items"]
                         if item["scopeType"] == "INCLUDED"],
        }, "PATCH")
        proposal = write("proposal", owner, path + "/proposals", {
            "candidateRevisionId": contract["revisionId"], "expectedDraftVersion": contract["rowVersion"],
            "expectedEpoch": contract["stateEpoch"], "expectedPreviewHash": contract["snapshotHash"],
        })
        pending = self.submit_proposal(write, "submit", owner, proposal)
        result["proposalId"] = pending["proposalId"]
        if key == "agreement":
            return result
        self.accept_proposal(write, "confirm", maker, pending)
        agreement = self.step(f"{key}/agreement", owner, "GET", path + "/agreement")
        if key in ("change", "completed"):
            request = write("change", owner, path + "/work-requests", {
                "baseRevisionId": agreement["revisionId"], "expectedEpoch": epoch("change"),
                "description": "예약이 확정된 고객이 안내를 한 번 받을 수 있도록 추가해 주세요.",
                "targetRequirementIds": [str(agreement["contract"]["items"][0]["requirementId"])],
            })
            result["workRequestId"] = request["workRequestId"]
            if key == "change":
                return result
            revision = write("revision", maker, f"/work-requests/{request['workRequestId']}/change-drafts", {
                "baseRevisionId": agreement["revisionId"], "expectedEpoch": epoch("revision"),
                "expectedRequestVersion": request["rowVersion"], "requestKind": "CHANGE",
                "classificationReason": "최초 계약의 제외 항목을 별도 비용과 일정으로 추가합니다.",
                "amountDeltaWon": 100000, "durationDeltaDays": 2,
                "patches": [{"title": "확정 안내", "text": "예약 확정 안내를 한 번 표시합니다.",
                             "kind": "FUNCTION", "scopeType": "INCLUDED", "criteria": [{"inspectorType": "CLIENT",
                                 "method": "예약을 확정하고 안내 횟수를 확인합니다.", "expectedResult": "안내가 한 번 표시됩니다.",
                                 "environmentNote": "합성 예약 계정"}]}],
            })
            pending = self.submit_proposal(write, "submit-change", maker, revision)
            self.accept_proposal(write, "confirm-change", owner, pending)
            agreement = self.step(f"{key}/revised-agreement", owner, "GET", path + "/agreement")
        if key == "develop":
            return result
        result.update(self.review_and_pay(key, write, path, agreement, owner, maker, epoch))
        return result

    def submit_proposal(self, write, label, actor, proposal):
        return write(label, actor, f"/proposals/{proposal['proposalId']}/submit", {
            "expectedCandidateRevisionId": proposal["revisionId"], "expectedCandidateRowVersion": proposal["candidateRowVersion"],
            "expectedEpoch": proposal["stateEpoch"], "expectedPreviewHash": proposal["snapshotHash"],
            "confirmAgreement": True, "expiresAt": self.expires(2),
        })

    @staticmethod
    def accept_proposal(write, label, actor, pending):
        return write(label, actor, f"/proposals/{pending['proposalId']}/accept", {
            "snapshotHash": pending["snapshotHash"], "expectedEpoch": pending["stateEpoch"], "confirmAgreement": True,
        })

    def documents(self, project):
        owner, maker = project["client"], project["developer"]
        workspace = project["workspaceId"]
        path = f"/workspaces/{workspace}/documents"

        def upload(label, actor, filename, content):
            boundary = "ddalkkak-demo-" + self.tag
            data = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
                    f"Content-Type: text/plain\r\n\r\n{content}\r\n--{boundary}--\r\n").encode()
            return self.step(f"review/workspace-upload/{label}", actor, "POST", path, data,
                             content_type=f"multipart/form-data; boundary={boundary}")["documentId"]

        def share(label, actor, document):
            self.step(f"review/workspace-share/{label}", actor, "PUT", f"/documents/{document}/grants/{workspace}",
                      {"shareEnabled": True, "aiAllowed": False})

        private = upload("private", owner, "private-notes.txt", "합성 운영 메모. 의뢰인만 확인합니다.")
        shared = upload("criteria", owner, "acceptance-notes.txt", "합성 검수 기준\n수업 시작 24시간 전까지 취소할 수 있습니다.")
        share("criteria", owner, shared)
        fulfillment = upload("delivery", maker, "delivery-notes.txt",
                             "합성 납품 메모\n수업 목록 → 신청 상세 → 취소 버튼 순서로 확인합니다.")
        share("delivery", maker, fulfillment)
        developer = self.browser(maker)
        check(bool(developer.get(f"/documents/{shared}/content", binary=True)), "공유 문서를 열 수 없습니다.")
        check(bool(self.browser(owner).get(f"/documents/{fulfillment}/content", binary=True)), "공유 납품 문서를 열 수 없습니다.")
        for actor, doc in ((developer, private), (self.browser("viewer"), shared)):
            try:
                actor.get(f"/documents/{doc}/content", binary=True)
            except ApiError as error:
                check(error.status == 404, "첨부 문서가 권한 정책과 다른 상태를 반환합니다.")
            else:
                raise RuntimeError("다른 계정이 비공개 첨부 문서를 열었습니다.")
        project.update(privateDocumentId=private, sharedDocumentId=shared, deliveryDocumentId=fulfillment)

    def feedback(self, project, *, key="completed"):
        path = f"/workspaces/{project['workspaceId']}/feedback"
        self.step(f"{key}/feedback-client", project["client"], "POST", path, {
            "confirmProfileSharing": True, "body": "예약 기준을 문서로 정리해 주어 검수 전에 직접 확인할 수 있었어요.",
            "tags": ["CLEAR", "THOROUGH"],
        })
        self.step(f"{key}/feedback-developer", project["developer"], "POST", path, {
            "confirmProfileSharing": True, "body": "업무 범위와 재검수 결과를 구체적으로 남겨 주셨어요.",
            "tags": ["CLEAR", "RESPONSIVE"],
        })
        client = self.browser(project["client"]).get(path)
        developer = self.browser(project["developer"]).get(path)
        check(client["mine"] and developer["mine"] and client["mine"] == developer["received"]
              and developer["mine"] == client["received"], "완료 거래에서 양측 후기가 일치하지 않습니다.")

    def workspace_features(self):
        projects = self.state["projects"]
        features = self.state.setdefault("features", {})
        for name, label, project, create in (
            ("documents", "문서 공유", projects["review"], self.documents),
            ("feedback", "상호 후기", projects["completed"], self.feedback),
        ):
            if features.get(name) == "READY":
                continue
            owner = self.browser(project["client"])
            path = f"/workspaces/{project['workspaceId']}"
            owner.get(path)
            try:
                owner.get(f"{path}/{name}")
            except ApiError as error:
                if error.status != 404 or error.code not in ("RESOURCE_NOT_FOUND", ""):
                    raise
                features[name] = "PENDING"
                print(f"{label} 대기 • 현재 Java/DB에 기능이 준비되면 같은 명령으로 추가할 수 있습니다.", flush=True)
            else:
                create(project)
                features[name] = "READY"
            save_receipt(self.receipt, self.state)

    def review_and_pay(self, key, write, path, agreement, owner, maker, epoch):
        revision = agreement["revisionId"]

        def delivery(label, previous=None, correction=None):
            fixes = [] if correction is None else [{
                "criterionId": correction["criterionId"], "workRequestId": correction["workRequestId"],
                "correctionText": "신청 조건의 경계에서 결과가 잘못 표시되는 오류를 수정했습니다.",
                "verificationText": "조건의 경계 전후에서 다시 확인했습니다.", "evidenceArtifactIndex": 0,
            }]
            draft = write(label, maker, path + "/deliveries", {
                "revisionId": revision, "expectedEpoch": epoch(label), "previousDeliveryId": previous,
                "releaseRef": f"demo-{self.tag}-{label}", "notes": "합성 납품본과 기능 확인 기록입니다.",
                "artifacts": [{"label": "합성 검수 링크", "url": "https://example.com/"}],
                "checks": [{"criterionId": str(item["id"]), "result": "PASS", "evidence": "합성 시연 자체 확인"}
                           for item in agreement["contract"]["criteria"]],
                "corrections": fixes,
            })
            delivery_path = f"/deliveries/{draft['deliveryId']}"
            proof = {"revisionId": revision, "expectedDeliveryHash": draft["deliveryHash"]}
            submitted = write(label + "-submit", maker, delivery_path + "/submit",
                              {**proof, "expectedEpoch": epoch(label + "-submit")})
            inspection = write(label + "-review", maker, delivery_path + "/request-review", {
                "revisionId": revision, "expectedDeliveryHash": submitted["deliveryHash"], "expectedEpoch": epoch(label + "-review"),
            })
            return inspection

        def observe(label, inspection, failed=False):
            inspect_path = f"/inspections/{inspection['inspectionId']}"
            observed = write(label, owner, inspect_path + "/observations", {
                "expectedVersion": inspection["rowVersion"], "expectedEpoch": epoch(label),
                "observations": [{"criterionId": item["criterionId"], "result": "FAIL" if failed and i == 0 else "PASS",
                                  "actualResult": "경계 조건에서 계약과 다르게 동작합니다." if failed and i == 0 else item["expectedResult"],
                                  "evidenceArtifactIds": []} for i, item in enumerate(inspection["criteria"])],
            })
            proof = {"expectedVersion": observed["rowVersion"], "expectedEpoch": epoch(label + "-decide")}
            if failed:
                return write(label + "-fix", owner, inspect_path + "/changes-request", {
                    **proof, "criterionIds": [observed["criteria"][0]["criterionId"]], "message": "경계 조건을 수정해 주세요.",
                })
            # Only this synthetic fixture uses a known, public sample artifact.
            delivery_row = inspection["delivery"]
            if not delivery_row.get("accessConfirmedAt"):
                if not delivery_row["artifacts"] or any(
                    artifact.get("url") != "https://example.com/" for artifact in delivery_row["artifacts"]
                ):
                    raise RuntimeError("합성 시연 자료가 아닌 납품물은 직접 접근 여부를 확인해 주세요.")
                accessed = write(label + "-access", owner,
                                 f"/deliveries/{inspection['deliveryId']}/access-confirmation", {
                                     "revisionId": revision, "expectedEpoch": proof["expectedEpoch"],
                                     "expectedDeliveryHash": delivery_row["deliveryHash"],
                                 })
                check(accessed.get("accessConfirmedAt"), "합성 검수 자료의 접근 확인에 실패했습니다.")
                proof["expectedEpoch"] = accessed["stateEpoch"]
            return write(label + "-accept", owner, inspect_path + "/accept", {**proof, "confirmAcceptance": True})

        inspection = delivery("first")
        if key == "review":
            return {"inspectionId": inspection["inspectionId"]}
        if key in ("correction", "completed"):
            failed = observe("failed", inspection, failed=True)
            if key == "correction":
                return {"inspectionId": failed["inspectionId"], "workRequestId": failed["correctionRequests"][0]["workRequestId"]}
            inspection = delivery("second", inspection["deliveryId"], failed["correctionRequests"][0])
        accepted = observe("passed", inspection)
        settlement = write("settlement", owner, path + "/settlement", {
            "revisionId": revision, "deliveryId": accepted["deliveryId"], "inspectionId": accepted["inspectionId"],
            "expectedAgreementHash": agreement["snapshotHash"], "expectedDeliveryHash": accepted["delivery"]["deliveryHash"],
            "expectedInspectionVersion": accepted["rowVersion"], "expectedEpoch": epoch("settlement"),
        })
        settlement_path = f"/settlements/{settlement['settlementId']}"

        def proof(value):
            return {"expectedVersion": value["rowVersion"], "expectedEpoch": value["stateEpoch"], "basisHash": value["basisHash"]}

        def pay(label, value, amount, confirm=True):
            recorded = write(label, owner, settlement_path + "/payments", {
                **proof(value), "amountWon": amount, "paidOn": self.date(0), "methodMemo": "합성 지급 기록. 실제 이체 없음.",
            })
            if not confirm:
                return recorded
            last = recorded["payments"][-1]
            return write(label + "-receipt", maker, f"/payment-records/{last['paymentRecordId']}/receipt", {
                **proof(recorded), "expectedPaymentVersion": last["rowVersion"], "decision": "CONFIRM",
            })

        share = settlement["agreedTotalWon"] // 2
        partial = pay("payment-1", settlement, share)
        remaining = pay("payment-2", partial, settlement["agreedTotalWon"] - share, confirm=key == "completed")
        result = {"inspectionId": accepted["inspectionId"], "settlementId": settlement["settlementId"]}
        if key == "payment":
            return result
        settled = write("paid", owner, settlement_path + "/complete", {**proof(remaining), "confirmComplete": True})
        write("complete", owner, path + "/completion", {**proof(settled), "confirmComplete": True})
        return result

    def verify(self, market, projects):
        viewer = self.browser("viewer")
        public = viewer.get("/postings?" + urlencode({"q": f"[시연 {self.tag}]", "limit": 20}))["items"]
        expected = {row["postingId"] for key, row in market["postings"].items() if key != "canceled"}
        actual = {row["postingId"] for row in public}
        check(expected <= actual, "공개 모집 중 시연 공고 일부가 검색되지 않습니다.")
        check(market["postings"]["canceled"]["postingId"] not in actual, "취소 공고가 공개 검색에 표시됩니다.")
        restaurant = market["postings"]["restaurant"]["postingId"]
        applications = self.browser("shop").get(f"/postings/{restaurant}/applications")["items"]
        check(len(applications) == 3, "식당 시연 공고의 지원서가 3건이 아닙니다.")
        check(not viewer.get("/members/me/workspaces")["items"], "미참여 계정의 내 작업에 시연 프로젝트가 표시됩니다.")
        selected = self.browser("python").get(f"/selection-offers/{market['pendingSelection']}")
        check(selected["status"] == "PENDING", "공개 모집의 선정 요청이 수락 대기 상태가 아닙니다.")
        self.verify_projects(projects)

    def verify_projects(self, projects):
        payment = self.browser("react").get(f"/settlements/{projects['payment']['settlementId']}")
        check(0 < payment["receivedTotalWon"] < payment["agreedTotalWon"] and payment["pendingTotalWon"] > 0,
              "분할 정산에 확인된 수령액과 수령 대기액이 모두 필요합니다.")
        for project in projects.values():
            if "workspaceId" not in project:
                continue
            for alias, side in ((project["client"], "CLIENT"), (project["developer"], "DEVELOPER")):
                page = self.browser(alias).get("/members/me/workspaces")["items"]
                check(any(row["workspaceId"] == project["workspaceId"] and row["mySide"] == side for row in page),
                      f"{project['title']}의 {side} 내 작업 목록에 접근할 수 없습니다.")

    def prepare_members(self, registration):
        state = self.state
        accounts = state.setdefault("accounts", {})
        accounts["viewer"] = self.account("viewer", "열람 검증 계정", registration)
        save_receipt(self.receipt, state)
        viewer = self.browser("viewer")
        policy = viewer.get("/developer-profile-policy")["version"]
        skills = {item["code"]: item["skillId"] for item in viewer.get("/skills?limit=50")["items"]}
        missing = {code for developer in self.catalog["developers"].values() for code in developer["skills"]} - skills.keys()
        check(not missing, "누락된 기술 기준 데이터: " + ", ".join(sorted(missing)))
        names = self.catalog["clients"] | {alias: developer["nickname"] for alias, developer in self.catalog["developers"].items()}
        print(f"회원 계정 {len(names) + 1}개 준비 중", flush=True)
        for alias, name in names.items():
            accounts[alias] = self.account(alias, name, registration)
            save_receipt(self.receipt, state)
        self.profiles(policy, skills)
        print(f"개발자 프로필 {len(self.catalog['developers'])}개 준비 완료", flush=True)

    def prepare_projects(self):
        state = self.state
        state["projects"] = {}
        for row in self.catalog["projects"]:
            print(f"프로젝트 생성 중 • {row[3]}", flush=True)
            state["projects"][row[0]] = self.project(row)
            save_receipt(self.receipt, state)

    def seed_core(self, registration):
        state = self.state
        self.prepare_members(registration)
        state["market"] = self.marketplace()
        self.prepare_projects()
        self.verify(state["market"], state["projects"])
        state["status"] = "READY_CORE"
        save_receipt(self.receipt, state)

    def run(self, registration):
        state = self.state
        if state["status"] != "READY_CORE":
            self.seed_core(registration)
        self.workspace_features()
        if all(value == "READY" for value in state["features"].values()):
            state["status"] = "READY"
            del state["results"]
            save_receipt(self.receipt, state)


def loopback_url(value):
    url = urlsplit(value)
    if (url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost", "::1") or not url.port or url.username
            or url.password or url.path not in ("", "/") or url.query or url.fragment):
        raise argparse.ArgumentTypeError("로컬 Java 주소를 포트와 함께 입력해 주세요. 예) http://127.0.0.1:8080")
    host = "[::1]" if url.hostname == "::1" else url.hostname
    return f"http://{host}:{url.port}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", type=loopback_url, default="http://127.0.0.1:8080")
    parser.add_argument("--batch", default="market-v2", help="로컬 적재 기록 이름. 다른 이름으로 새 시연 묶음을 생성합니다.")
    parser.add_argument("--apply", action="store_true", help="격리 개발 DB를 실행 중일 때 실제 계정과 거래를 만듭니다.")
    args = parser.parse_args()
    if not (args.batch.isascii() and args.batch.replace("-", "").isalnum() and len(args.batch) <= 32):
        parser.error("--batch에는 영문, 숫자, 하이픈을 32자 이내로 입력해 주세요.")
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    receipt = RUNS / args.batch / "receipt.json"
    if not args.apply:
        developers = catalog["developers"]
        active = sum(developer["status"] == "AVAILABLE" for developer in developers.values())
        experiences = sum(len(developer["experiences"]) for developer in developers.values())
        print(f"의뢰인 {len(catalog['clients'])}명, 개발자 {len(catalog['developers'])}명, 열람 계정 1명")
        print(f"개발 경험 {experiences}건, 프로필 추천 참여 조건 충족 {active}명")
        print(f"모집 공고 {len(catalog['postings']) - 1}건, 취소 공고 1건, 지원 {6 + len(catalog['extraApplications'])}건")
        print(f"직접 초대·프로젝트 {len(catalog['projects'])}개 / 적재 대상 {args.base_url} / 실행 시 --apply 사용")
        return
    try:
        registration = Browser(args.base_url).get("/registration-policy")
    except URLError as error:
        raise RuntimeError(f"로컬 Java 서버 {args.base_url}에 연결할 수 없습니다. {error.reason}") from None
    check(registration["status"] == "DRAFT", "개발 가입 안내(DRAFT)가 적용된 격리 Java 서버에서만 실행할 수 있습니다.")
    try:
        Browser(args.base_url).get("/postings?limit=1")
    except ApiError as error:
        raise RuntimeError(f"공고 조회 사전 점검에 실패했습니다. Java의 db 프로필과 v3 MySQL 연결을 확인하세요. {error}") from None
    receipt.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = receipt.parent / ".running"
    try:
        lock.mkdir()
    except FileExistsError:
        raise RuntimeError(f"이미 적재 중이거나 이전 실행이 비정상 종료되었습니다. {lock}") from None
    try:
        if receipt.exists():
            state = json.loads(receipt.read_text(encoding="utf-8"))
            check(state.get("catalogVersion") == catalog["version"], "이 묶음의 데이터 버전이 다릅니다. 새 --batch 이름을 사용해 주세요.")
        else:
            state = {"status": "IN_PROGRESS", "baseUrl": args.base_url, "catalogVersion": catalog["version"], "tag": secrets.token_hex(3),
                     "password": secrets.token_urlsafe(24), "startedAt": datetime.now(timezone.utc).isoformat(), "results": {}}
            save_receipt(receipt, state)
        seed = Seed(args.base_url, catalog, receipt, state)
        seed.rebind()
        if state["status"] == "READY":
            print(f"이미 적재한 묶음입니다. {receipt}")
            return
        seed.run(registration)
        if state["status"] == "READY":
            print(f"시연 데이터 적재와 API 검증 완료 • 계정과 시나리오 정보 {receipt}")
        else:
            print(f"계정·공고·프로젝트 적재 완료 • 대기 기능과 로그인 정보 {receipt}")
    finally:
        lock.rmdir()


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, URLError, ValueError) as error:
        sys.exit(str(error))
