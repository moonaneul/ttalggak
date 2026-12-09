"""Keep ruled table cells together and detect pages with uncovered image content."""


def contains(box, x, y):
    left, top, right, bottom = box
    return left <= x < right and top <= y < bottom


def char_in_box(char, box):
    return contains(box, (char["x0"] + char["x1"]) / 2, (char["top"] + char["bottom"]) / 2)


def uncovered_image(page):
    for image in page.images:
        box = image["x0"], image["top"], image["x1"], image["bottom"]
        width = min(box[2], page.width) - max(box[0], 0)
        height = min(box[3], page.height) - max(box[1], 0)
        if (width >= page.width * 0.4 and height >= page.height * 0.2
                and width * height >= page.width * page.height * 0.15
                and not any(char["text"].strip() and char_in_box(char, box) for char in page.chars)):
            return True
    return False


def ruled_rows(page):
    tables = []
    for table in page.find_tables():
        rows = []
        for index, (row, extracted) in enumerate(zip(table.rows, table.extract()), 1):
            cells = [(value, box) for value, box in zip(extracted, row.cells)
                     if value and box and value.strip()]
            if cells:
                rows.append((index, row.bbox, cells))
        if sum(len(cells) >= 2 for _, _, cells in rows) >= 2:
            tables.append((table.bbox, rows))
    if not tables:
        return None

    outside = page.filter(lambda item: item["object_type"] == "char"
                          and not any(char_in_box(item, box) for box, _ in tables))
    lines = [(line["top"], line["x0"], None, line["text"])
             for line in outside.extract_text_lines(return_chars=False)]
    for number, (box, rows) in enumerate(sorted(tables, key=lambda table: (table[0][1], table[0][0])), 1):
        for row_number, row_box, cells in rows:
            lines.append((row_box[1], box[0], (number, row_number), cells))

    parts = []
    table_rows = []
    offset = 0
    for _, __, row_id, value in sorted(lines, key=lambda line: line[:2]):
        if row_id is None:
            line = value
        else:
            cells = []
            end = offset
            for raw, box in value:
                cell = " ".join(raw.splitlines()).strip()
                cells.append({"text": cell, "start": end, "end": end + len(cell), "bbox": list(box)})
                end += len(cell) + 2
            line = "  ".join(cell["text"] for cell in cells)
            table_rows.append({"table": row_id[0], "row": row_id[1], "start": offset,
                               "end": offset + len(line), "cells": cells})
        parts.append(line)
        offset += len(line) + 1
    return "\n".join(parts), {"coordinate_system": "pdf_points_top_left", "rows": table_rows}
