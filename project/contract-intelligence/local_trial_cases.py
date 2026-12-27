"""Synthetic-only new development transfer case, never final blind acceptance.

The fixture uses the existing single-payment business data contract.
No real payment, personal, company or project data.
"""
from copy import deepcopy
import contract_basis as cb
import legal_kb as kb
from test_contract_basis import basis_fixture

SECOND_CASE = "payment-approval-delay-02"
CASES = (SECOND_CASE, "application-saved", "application-incomplete", "direct-saved", "review-payment-transfer-01")
TRANSFER_CASE = "review-payment-transfer-01"


def make_case(name):
    kb.need(name in CASES, "UNKNOWN_SYNTHETIC_TRIAL_CASE")
    if name == SECOND_CASE:
        b=basis_fixture(True,True)
        b["guard"].update(workspaceId="521",revisionId="721",snapshotHash="c"*64)
        b["proposalContext"].update(invitationId="3102",invitationSnapshotHash="1"*64)
        b["items"][0].update(title="재고 내역 관리",text="재고 수량 변동 이력과 월별 보고서 조회")
        b["items"][0]["origin"]["sourceItem"].update(title="재고 관리 도구",text="월 단위 수량 변경 이력 조회")
        b["baseDurationDays"]=b["durationDays"]=17
        b["baseAmountWon"]=b["amountWon"]=1850000
        clause="월별 보고서 기능의 인수 확인 후 회계팀의 지급 승인을 거쳐 용역대금을 송금한다."
        b["savedTerms"]["paymentClause"]=clause
        b["payments"][0].update(amountWon=b["amountWon"],conditionText=clause,dueDate=None)
        b["criteria"][0].update(method="월별 화면에서 변경 내역 조회",expectedResult="등록한 입출고 기록과 일치",environmentJson="{}")
        return cb.validate_basis(b)
    if name != TRANSFER_CASE:
        return basis_fixture(name != "application-incomplete", name == "direct-saved")
    b = deepcopy(basis_fixture(True, False))
    b["guard"] = {"workspaceId":"501", "revisionId":"701", "rowVersion":2, "stateEpoch":4, "snapshotHash":"e"*64}
    b["actorRole"] = "DEVELOPER"
    b["proposalContext"].update(postingRevisionId="601", applicationRevisionId="602", applicationVersion=2,
                                applicationHash="f"*64, workPlan="예약 조회 화면 및 CSV 내보내기 기능 구현",
                                additionalCosts="추가 기능은 서면 요청 후 협의", availableStartProposal="2027-01-11")
    b["baseAmountWon"], b["baseDurationDays"] = 2_100_000, 18
    b["amountWon"], b["durationDays"] = 2_400_000, 21
    item = b["items"][0]
    item.update(requirementId="801", title="예약 현황 조회", text="관리자가 예약 현황을 조회하고 CSV로 내려받을 수 있도록 구현",
                additionalAmountWon=300_000, additionalDays=3)
    origin = item["origin"]
    origin.update(postingItemId="901", threadId="903", replyId="904",
                  originalAnswerText="조회 기능 포함, CSV 내보내기 추가 비용 및 기간 반영")
    origin["sourceItem"].update(sourceId="901", title="예약 관리 화면", text="관리자 예약 조회 및 CSV 내보내기")
    condition = "최종 납품 및 검수가 완료되고 의뢰인의 내부 결재가 완료되면 전액 지급한다."
    b["savedTerms"] = {"paymentClause": condition, "additionalCosts":"별도 기능은 서면 변경 합의 후 반영",
                       "sourceCodeClause":"납품 시 자체 작성한 소스코드 전달", "defectSupportClause":"검수 결과에 따른 오류 수정 범위는 별도 합의",
                       "cancellationClause":"해지 시 진행된 업무와 인수 자료에 관하여 별도 협의"}
    b["schedule"].update(reviewDays=7, recheckDays=3)
    b["criteria"] = [{"criterionId":"802", "requirementId":"801", "inspectorType":"CLIENT",
                      "method":"테스트 계정으로 예약 조회 후 CSV 파일 확인", "expectedResult":"등록된 테스트 예약 목록 일치",
                      "environmentJson":"{}", "required":True}]
    b["payments"] = [{"sequenceNo":1, "amountWon":2_400_000, "conditionText":condition, "dueDate":None}]
    return cb.validate_basis(b)


def purpose(name):
    return "NEW_SYNTHETIC_DEVELOPMENT_TRANSFER_NOT_BLIND_ACCEPTANCE" if name in (TRANSFER_CASE,SECOND_CASE) else "REPEATED_DEVELOPMENT_REGRESSION"
