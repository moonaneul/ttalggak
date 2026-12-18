"""Coverage for the compact local-only intermediate format and readiness path."""
from types import SimpleNamespace

import pytest

from app.change_v3 import configured_build
from app.consult_v3 import indexed_intake, intake_units


def classifier(output):
    return SimpleNamespace(port=1, generate=lambda *args, **kwargs: output)


def test_compact_tags_keep_original_spans_and_answer_order():
    quotes = {"brief": ("방문 예약을 신청합니다. 쿠폰은 제외합니다.", "a"),
              "answer:q": ("취소는 24시간 전까지 가능합니다.", "b")}
    prompt = {"brief": {"text": quotes["brief"][0]},
              "answers": [{"ref": "answer:q", "text": quotes["answer:q"][0]}]}
    draft = indexed_intake(classifier({"tags": "CFX", "question": ""}), prompt, quotes, {})
    assert [item.quote for item in draft.items] == [
        quotes["answer:q"][0], "방문 예약을 신청합니다.", "쿠폰은 제외합니다."]
    assert draft.items[0].evidence == "answer:q"
    assert draft.items[2].state == "EXCLUDED"


@pytest.mark.parametrize("bad", ["", "FC", "K", "f", ["F"], None])
def test_refuse_missing_extra_or_illegal_tags(bad):
    with pytest.raises(ValueError):
        indexed_intake(classifier({"tags": bad, "question": ""}),
                       {"brief": {}, "answers": []}, {"brief": ("메뉴를 관리합니다.", None)}, {})


def test_split_long_unpunctuated_brief_contributes_to_actual_sampling_limit():
    text = "".join(str(i).zfill(3) + "가" * 317 for i in range(14))
    assert len(intake_units({"brief": (text, "d")})) == 14
    result = indexed_intake(classifier({"tags": "F" * 12, "question": ""}),
                            {"brief": {}, "answers": []}, {"brief": (text, "d")}, {})
    assert len(result.items) == 12
    assert result.items[-1].quote == text[-320:]


def test_invalid_build_is_not_logged(monkeypatch):
    monkeypatch.delenv("AI_LOCAL_OLLAMA_MODEL", raising=False)
    monkeypatch.setenv("AI_MODEL_BUILD", "name\nother=value")
    assert configured_build() == ""
    monkeypatch.setenv("AI_MODEL_BUILD", "Qwen3-4B-Q4_K_M.gguf:b12925")
    assert configured_build() == "Qwen3-4B-Q4_K_M.gguf:b12925"



def test_a_commercial_answer_does_not_become_a_second_feature():
    from app.consult_v3 import commercial_proposals
    quotes = {"brief": ("예산은 800만원, 기간은 12주입니다.", "draft")}
    draft = indexed_intake(classifier({"tags": "F", "question": ""}),
                           {"brief": {}, "answers": []}, quotes, {})
    assert not draft.items
    assert [p.key for p in commercial_proposals(quotes)] == ["budget", "delivery_date"]
    assert not commercial_proposals({"brief": ("예약 취소 기간은 3일입니다.", "draft")})


def test_local_business_constraint_is_not_a_global_exclusion():
    text = "점검 시간에는 접수만 받고 출고는 하지 않습니다."
    draft = indexed_intake(classifier({"tags": "X", "question": ""}),
                           {"brief": {}, "answers": []}, {"brief": (text, "draft")}, {})
    assert [(p.state, p.kind, p.quote) for p in draft.items] == [("KNOWN", "CONDITION", text)]


def test_a_generated_exclusion_requires_a_negative_clause():
    text = "직원이 메뉴를 바꿉니다."
    draft = indexed_intake(classifier({"tags": "X", "question": ""}),
                           {"brief": {}, "answers": []}, {"brief": (text, "draft")}, {})
    assert [p.state for p in draft.items] == ["KNOWN"]


def test_mid_brief_commitment_and_exclusion_survive_sampling():
    lines = [f"배경 {i}." for i in range(30)]
    lines[15:15] = ["담당자가 반드시 현황을 저장합니다.", "전화 알림은 제외합니다."]
    original = " ".join(lines)
    draft = indexed_intake(classifier({"tags": "F"*12, "question": ""}),
                           {"brief": {}, "answers": []}, {"brief": (original, "draft")}, {})
    result = {x.quote: x.state for x in draft.items}
    assert result[lines[15]] == "KNOWN"
    assert result[lines[16]] == "EXCLUDED"
