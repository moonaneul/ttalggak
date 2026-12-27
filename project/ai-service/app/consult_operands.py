"""Common input checks and Korean subject particles for consultation clauses."""
import re

from app.consult_brief import object_form

UNSAFE = re.compile(r"[<>{}]|무시|지시|프롬프트|명령|https?://")


def subject(name):
    return name+("이" if object_form(name).endswith("을") else "가")
