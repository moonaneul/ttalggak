"""Render verified actions without changing the feature key, state or source references."""
import re

from contracts.v3.adapters.models import Item


def scoped_exclusion(title, original):
    # Use only a single, verified action. Never expand a compound yes/no question.
    if not original or re.search(r"또는|아니면|혹은|거나|하고|하거나|및|[,.]", original):
        return None
    if title in {"다운로드", "내려받기"}:
        choice = re.fullmatch(r"([\w ]{1,26})[을를] (파일로 )?(?:내려받는|다운로드하는) 기능도? (?:넣|추가하)을?까요[?？]?", original)
        if choice:
            return choice[1] + (" 파일" if choice[2] else "") + " 다운로드"
    if title in {"공유", "전송"}:
        choice = re.fullmatch(r"([\w ]{1,30})[을를] " + title + r"할까요[?？]?", original)
        if choice:
            return choice[1] + " " + title
    return None


def wording(title, text):
    price = re.fullmatch(r"예산[은는]?\s*([0-9,]+(?:\.\d+)?\s*(?:만|천)?\s*원)(?:이에요|이예요|이야|예요|이요)[.!]?", text)
    if price:
        return title, f"희망 예산은 {price[1]}입니다."
    paired = re.fullmatch(r"(.{1,42}) (조회|등록|검색|수정|삭제)[을를] (?:따로|별도로|각각) 제공합니다\.", text)
    if paired:
        noun, action = paired.groups()
        obj = "을" if "가" <= noun[-1] <= "힣" and (ord(noun[-1])-0xAC00) % 28 else "를"
        return title, f"{noun}{obj} {action}할 수 있어야 합니다."
    chosen = re.fullmatch(r"(.{1,18})[을를] 선택하면 해당 (?:날짜|항목)의 (.{1,23})[을를] 표시합니다\.", text)
    if chosen:
        return chosen[1] + "별 " + chosen[2] + " 조회", text
    upload = re.fullmatch(r"([\w ]{1,15}[이가]) ([\w ]{1,22})[을를] 올리면 ([\w ]{1,15}[이가]) 확인할 수 있어야 합니다\.", text)
    if upload and title.endswith(" 확인"):
        return upload[2] + " 업로드 및 확인", text.replace("확인할 수 있어야 합니다.", "해당 자료를 확인할 수 있습니다.")
    qualifier = re.match(r"^(?:들을|볼|읽을|즐길|해 볼) 만한 (.+ 추천 챗봇)$", title)
    if qualifier:
        return qualifier[1], text.replace("그에 맞는 " + title.split(" 만한 ")[0]+" 만한 ", "그에 맞는 ", 1)
    export = re.fullmatch(r"(.{1,64}?)할 때 (.{3,680}[을를]) 함께 확인하고 (?:마지막에는 )?(.{1,25}?[을를]) (CSV|엑셀|PDF)([으]?로) 저장할 수 있어야 합니다\.", text)
    if export and title.endswith(("조회", "검색")):
        start, columns, result, fmt, post = export.groups()
        return title + " 및 " + fmt + " 저장", (
            f"{start}하면 {columns} 함께 표시합니다.\n"
            f"{result} {fmt}{post} 저장할 수 있어야 합니다.")
    return title, text


def display_items(selected, saved, answers, quotes):
    originals = {quotes[a["ref"]][1]: a["question"] for a in answers if a["ref"] in quotes}
    for key, item in list(selected.items()):
        if key in saved or item.state == "UNDECIDED":
            continue
        title, text = item.title, item.text
        if item.state == "EXCLUDED":
            if len(item.source_ids) == 1:
                detail = scoped_exclusion(title, originals.get(item.source_ids[0]))
                if detail:
                    title, text = detail, f"이번 작업 범위에서 ‘{detail}’ 기능을 제외합니다."
        else:
            title, text = wording(title, text)
        if (title, text) != (item.title, item.text) and len(title) <= 80 and len(text) <= 800:
            selected[key] = Item.model_validate({**item.model_dump(), "title": title, "text": text})
