"""The fallback cannot authorize an inferred answer or fill omissions with guesses."""
from time import monotonic
import pytest
from app.consult_linked_proposal import read_decision


class ReplyModel:
    port=1
    def __init__(self, **proposal):
        self.deadline=monotonic()+21
        self.proposal=proposal

    def generate(self,*args,**kwargs):
        return self.proposal


def test_voted_proposal_can_be_declined():
    model=ReplyModel(answer="빼고 가죠.",state="EXCLUDED",title="버스 위치 표시",
                     text="버스 위치는 표시하지 않습니다.")
    title,text,state,_=read_decision(model,"버스 위치를 화면에 표시할까요?","이번에는 빼고 가죠.")
    assert title=="버스 위치 표시" and state=="EXCLUDED" and "제외" in text


@pytest.mark.parametrize("answer,state,text",[
    ("제외합니다.","EXCLUDED","이번에는 제외합니다."),
    ("아니요.","KNOWN","위치를 자동으로 공개합니다."),
    ("아니요.","KNOWN","위치를 보여 줄 합니다."),
    ("아니요.","KNOWN","위치 3건을 표시합니다."),
    ("아니요.","KNOWN","지도 위치를 표시합니다."),
    ("아니요.","KNOWN","사용자 위치를 표시합니다."),
])
def test_reject_ungrounded_or_broken_answer(answer,state,text):
    m=ReplyModel(answer=answer,state=state,title="위치 표시",text=text)
    assert read_decision(m,"버스 위치를 표시할까요?","아니요. 이 기능은 제외할게요.") is None


def test_do_not_publish_deferred_feature():
    m=ReplyModel(answer="보류할게요",state="UNDECIDED",title="강의 노트 공유",
                 text="강의 노트를 공유합니다.")
    assert read_decision(m,"강의 노트를 공유할까요?","아직 보류할게요.")[1].endswith("결정하지 않았습니다.")


@pytest.mark.parametrize("title,text", [
    ("창고 재고를 표시합니다.", "창고 재고를 표시합니다."),
    ("창고 재고 표시", "창고 재고를 보여 줄 합니다."),
    ("창고 재고 표시", "창고 재고를 표시하는 기능을 합니다."),
    ("창고 재고 표시", "창고 재고를 표시할까요? 표시합니다."),
    ("창고 재고 표시", "창고 재고를 삭제합니다."),
    ("창고 재고 표시", "창고 주소를 표시합니다."),
    ("창고 재고 수정", "창고 재고를 표시합니다."),
])
def test_a_shared_noun_cannot_mask_a_malformed_or_different_operation(title, text):
    model = ReplyModel(answer="네", state="KNOWN", title=title, text=text)
    assert read_decision(model, "창고 재고를 표시할까요?", "네.") is None


def test_novel_display_proposal_preserves_the_requested_format():
    model = ReplyModel(answer="표로요", state="KNOWN", title="창고 재고 표 표시",
                       text="창고 재고를 표로 표시합니다.")
    assert read_decision(model, "창고 재고를 어떻게 표시할까요?", "표로요.") == (
        "창고 재고 표 표시", "창고 재고를 표로 표시합니다.", "KNOWN", "FEATURE")


class ExtractiveModel(ReplyModel):
    open_dialogue = True

    def generate(self, payload, schema, prompt, port, max_tokens):
        assert set(schema["required"]) == {"target", "predicate", "answer", "state", "title", "text"}
        assert len(payload) == 2 and "그대로 인용" in prompt and max_tokens <= 250
        return self.proposal


def grounded_turn(**changes):
    from app.consult_response_link import linked_decision
    data = dict(target="검수표", predicate="정렬해 둘까요", answer="최근 작성순으로요.", state="KNOWN",
                title="검수표 정렬 순서", text="수령 직후 검수표를 최근 작성순으로 정렬합니다.")
    model = ExtractiveModel(**{**data, **changes})
    return linked_decision(model, "수령 직후 검수표를 어떤 순서로 정렬해 둘까요?",
                           "기존 순서 말고 최근 작성순으로요.")


def test_extracts_a_standalone_condition_from_a_correction():
    assert grounded_turn() == ("검수표 정렬 순서", "수령 직후 검수표를 최근 작성순으로 정렬합니다.",
                               "KNOWN", "CONDITION")


@pytest.mark.parametrize("changes", [
    {"target": "주문서"}, {"predicate": "분류해 둘까요"}, {"answer": "기존 순서"},
    {"answer": "작성순으로요."}, {"state": "UNKNOWN"},
    {"title": "안내문 정렬 순서"}, {"text": "검수표를 최근 작성순으로 정렬합니다."},
    {"text": "수령 직전 검수표를 최근 작성순으로 정렬합니다."},
    {"text": "수령 직후 검수표를 오래된 작성순으로 정렬합니다."},
    {"text": "수령 직후 검수표를 최근 작성순으로 삭제합니다."},
    {"text": "수령 직후 검수표를 최근 작성순으로 자동 정렬합니다."},
    {"text": "수령 직후 검수표를 최근 작성순으로 정렬할 합니다."},
    {"text": "수령 직후 검수표를 최근 작성순으로 정렬합니다. 기록도 삭제합니다."},
])
def test_open_dialogue_checks_each_operand_not_just_word_overlap(changes):
    assert grounded_turn(**changes) is None


def test_shared_verb_keeps_time_filter_and_only_the_selected_option():
    from app.consult_response_link import linked_decision
    question = "발급 직후 증서를 문서로 저장할까요, 이미지로 저장할까요?"
    answer = "이미지로 부탁할래요."
    data = dict(target="증서", predicate="저장할까요", answer=answer, state="KNOWN", title="증서 저장 형식",
                text="발급 직후 증서를 이미지로 저장합니다.")
    assert linked_decision(ExtractiveModel(**data), question, answer) == (
        data["title"], data["text"], "KNOWN", "CONDITION")
    for wrong in ("발급 직후 증서를 문서로 저장합니다.", "발급 직후 증서를 문서와 이미지로 저장합니다."):
        data["text"] = wrong
        assert linked_decision(ExtractiveModel(**data), question, answer) is None


def test_deferred_condition_is_neither_a_promised_action_nor_a_removed_feature():
    from app.consult_response_link import linked_decision
    question = "직원이 검수하면 보류 목록을 어떻게 정리해 둘까요?"
    answer = "아직 결정하지 않았어요."
    data = dict(target="보류 목록", predicate="정리해 둘까요", answer=answer, state="UNDECIDED",
                title="보류 목록 정리", text="직원이 검수하면 보류 목록을 어떻게 정리할지는 아직 정하지 않았습니다.")
    assert linked_decision(ExtractiveModel(**data), question, answer)[2:] == ("UNDECIDED", "CONDITION")
    data["text"] = "직원이 검수하면 보류 목록을 정리합니다."
    assert linked_decision(ExtractiveModel(**data), question, answer) is None
