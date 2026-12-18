"""Identify explicitly deferred project dates and costs before feature discovery."""
import re

POSTPONE = re.compile(
    r"(?P<label>납품일|완성일|희망\s*완료일|완료일|개발\s*일정|예산|제작비|개발비|개발\s*예산)"
    r"(?:은|는|이|가)?\s*(?:아직\s*)?(?P<reason>협의\s*중|협의\s*예정|미정|논의\s*중|결정\s*전)"
    r"(?:이에요|예요|입니다|이요)?[.!。]?")


def pending_term(text):
    hit=POSTPONE.fullmatch(text.strip())
    if hit and ("완성일" in hit["label"] or "협의" in hit["reason"] or "논의" in hit["reason"]):
        return "budget" if re.search("예산|비",hit["label"]) else "delivery_date"
    return None
