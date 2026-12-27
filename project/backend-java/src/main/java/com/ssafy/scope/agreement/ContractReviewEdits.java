package com.ssafy.scope.agreement;

import java.util.Map;
import java.util.Set;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.node.ObjectNode;

/** Optional drafting examples for validated findings. Never persist or accept an agreement here. */
final class ContractReviewEdits {
    private ContractReviewEdits() {}

    static String sentence(String check) {
        return switch (check) {
            case "DATA_ACCESS" -> "개인정보는 양측이 지정한 담당자만 필요한 범위에서 열람하고, 담당자 변경 시 기존 접근 권한을 회수한다.";
            case "DATA_DISPOSAL" -> "작업 종료 시 양측은 보관할 자료와 삭제할 자료를 구분하고, 삭제 담당자는 처리 결과를 상대방에게 알린다.";
            case "SECRET_RANGE" -> "공유 자료 중 비공개로 표시한 자료는 지정된 담당자에게만 제공하며 외부 공유 전 상대방의 동의를 받는다.";
            case "SECRET_RETURN" -> "작업 종료 시 제공받은 비공개 자료와 사본을 반환하거나 합의한 방법으로 폐기하고 처리 내역을 전달한다.";
            case "LOSS_SCOPE" -> "양측은 배상 대상이 되는 손해의 범위와 제외 항목을 별도 합의서에 명시한다.";
            case "LOSS_PROOF" -> "손해가 발생하면 발생 일시와 내용, 확인 자료를 상대방에게 전달하고 양측이 원인과 범위를 확인한다.";
            case "COURT_RECORD" -> "관할에 관한 별도 합의는 양측이 확인한 문서로 남긴다.";
            case "COURT_SCOPE" -> "관할을 정하는 경우 대상 계약과 분쟁의 범위를 합의서에 명시한다.";
            case "DISPUTE_PROCESS" -> "이견이 생기면 쟁점과 근거 자료를 서면으로 공유한 뒤 양측 담당자가 해결 방안을 협의한다.";
            case "SCOPE_OUTPUT" -> "납품 시 포함 항목별로 결과물과 확인 방법을 정리한 목록을 함께 제공한다.";
            case "SCOPE_BOUNDARY" -> "제외 항목은 납품 범위에서 빼고 추가 요청이 있으면 변경 절차에 따라 별도로 합의한다.";
            case "CONFIRM_START" -> "양측은 작업에 필요한 자료와 접근 권한을 확인한 뒤 착수일을 서면으로 정한다.";
            case "DELAY_NOTICE" -> "일정 변경이 예상되면 사유와 예상 지연 기간을 공유하고 새 납품일을 서면으로 합의한다.";
            case "EXTRA_COST" -> "추가 작업을 시작하기 전에 개발자가 예상 비용과 소요 기간을 제시하고 양측이 서면으로 승인한다.";
            case "CHANGE_RECORD" -> "작업 범위, 금액 또는 일정이 달라지면 변경 전후 내용과 양측의 동의를 변경안에 기록한다.";
            case "EXIT_HANDOVER" -> "중도 종료 시 진행 중인 결과물과 제공 자료의 목록을 작성하고 인계 방법과 일정을 양측이 확인한다.";
            case "EXIT_SETTLEMENT" -> "중도 종료 시 양측이 완료한 항목을 확인하고 항목별 정산 금액과 지급일을 서면으로 합의한다.";
            case "TRANSFER_INTENT" -> "소스코드 인도와 별도로 저작재산권 양도 여부를 서면으로 합의한다. 양도하는 경우에만 그 대상과 범위를 명시한다.";
            case "TRANSFER_EXTENT" -> "양도하기로 한 코드와 권리의 범위를 목록으로 정하고 제3자의 권리는 구분하여 표시한다.";
            case "LICENSE_EXTENT" -> "이미 허용한 이용 범위는 유지하고, 외부 유지보수 업체 제공과 재배포 허용 여부를 별도로 합의한다.";
            case "LICENSE_INTENT" -> "소스코드의 사용 목적과 수정·재배포 허용 범위를 문서로 정하고 외부 라이선스는 별도로 표시한다.";
            case "FIX_SCOPE" -> "합의한 검수 기준과 다르게 동작하는 오류는 하자보수 대상으로, 신규 기능은 별도 변경 요청으로 구분한다.";
            case "FIX_PROCESS" -> "오류를 발견한 쪽은 사용 환경과 재현 절차, 기대한 결과와 실제 결과를 개발자에게 전달한다.";
            case "CHECK_METHOD" -> "검수 전에 양측이 테스트 환경과 사용 자료를 확인하고 같은 조건에서 결과를 재현한다.";
            case "CHECK_RESULT" -> "항목별 예상 결과와 실제 동작을 대조하고 일치하지 않는 항목은 수정 후 다시 검수한다.";
            default -> null;
        };
    }

    static String field(String topic) {
        return switch (topic) {
            case "PAYMENT" -> "paymentClause";
            case "IP_TRANSFER", "IP_LICENSE", "WORK_SCOPE" -> "sourceCodeClause";
            case "AMENDMENT" -> "additionalCosts";
            case "DEFECT" -> "defectSupportClause";
            case "EXIT_TERMS" -> "cancellationClause";
            default -> "";
        };
    }

    static JsonNode attach(JsonNode checked, Map<String,String> terms) {
        if (terms.isEmpty()) return checked;
        boolean payment = checked.has("paymentReview");
        JsonNode review = checked.path(payment ? "paymentReview" : "clauseReview");
        if (!Set.of("FACT_ONLY", "REVIEW_REQUIRED").contains(review.path("status").asText(""))) return checked;
        String topic = review.path("topic").asText("");
        String text;
        if (payment) {
            JsonNode timing = review.path("timing");
            String question = review.path("question").asText("");
            if (question.matches("(?s).*(지연|늦|지나|넘기|넘어|미지급).*")
                    && !question.matches("(?s).*(이자|위약|배상|분할|중도금|선금|수수료|세금|세액|증빙|해지|취소|환불|계좌|공제).*")) {
                text = "지급 지연이 예상되면 의뢰인은 즉시 개발자에게 사유와 예상 지급일을 서면으로 알린다. 양측이 새 지급일을 서면으로 합의하기 전까지 기존 지급 기한은 유지한다.";
            } else if (question.matches("(?s).*(첫날|휴일|계산|영업일|기산).*") && timing.path("dueDate").isNull()
                    && !"NO_DATE_OR_RECOGNIZED_TIMING".equals(timing.path("state").asText())) {
                text = "기존 지급 기한을 계산할 때 첫날과 휴일을 포함할지 양측이 서면으로 정한다.";
            } else if (!timing.path("dueDate").isNull()) {
                text = "지급 담당자는 약정 지급일에 맞춰 필요한 절차를 마치고 지급 내역을 상대방에게 전달한다.";
            } else if ("NO_DATE_OR_RECOGNIZED_TIMING".equals(timing.path("state").asText())) {
                text = "검수 완료일 다음 날부터 [일수]일 이내에 대금을 지급한다.";
            } else {
                text = "양측은 지급 기한의 기준일과 실제 지급 예정일을 확인해 서면으로 남긴다.";
            }
        } else {
            text = sentence(review.path("check").asText(""));
        }
        if (text == null || terms.values().stream().anyMatch(value -> value.contains(text))) return checked;
        ObjectNode edit = ((ObjectNode)checked).putObject("editSuggestion");
        edit.put("topic",topic);
        edit.put("field",field(topic));
        edit.put("addition",text);
        return checked;
    }
}
