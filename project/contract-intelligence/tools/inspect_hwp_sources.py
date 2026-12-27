"""Read-only inventory of the six supplied HWP 5 compound files.

Extracts clause *headings* for classification only, not a transformed contract
corpus. Does not launch HWP, execute document controls, or modify the inputs.
No external dependencies. A failed or protected container is not decrypted.
"""
from __future__ import annotations

import hashlib
import json
import re
import struct
import zlib
from pathlib import Path


NAMES = [
    "붙임1_SW종사자 표준근로계약서.hwp",
    "붙임2_SW종사자 표준도급계약서.hwp",
    "붙임3_정보시스템 개발구축 사업 표준계약서.hwp",
    "붙임4_정보시스템 유지관리 사업 표준계약서.hwp",
    "붙임5_상용SW 공급구축 사업 표준계약서.hwp",
    "붙임6_상용SW 유지관리 사업 표준계약서.hwp",
]
FREE, END = 0xFFFFFFFF, 0xFFFFFFFE
MAX = 16 * 1024 * 1024


def u32(b, off):
    return struct.unpack_from("<I", b, off)[0]


def u16(b, off):
    return struct.unpack_from("<H", b, off)[0]


def need(test, message):
    if not test:
        raise ValueError(message)


class CFB:
    def __init__(self, data):
        self.data = data
        need(data[:8] == bytes.fromhex("D0CF11E0A1B11AE1"), "not a CFB compound document")
        need(u16(data, 28) == 0xFFFE, "unexpected CFB byte order")
        need(u16(data, 30) in (9, 12) and u16(data, 32) == 6, "unknown sector layout")
        self.sec = 1 << u16(data, 30)
        self.msec = 1 << u16(data, 32)
        self.nsectors = (len(data) // self.sec) - 1
        self.cutoff = u32(data, 56)
        need(self.cutoff == 4096, "unexpected mini stream cutoff")
        fat_ids = [u32(data, i) for i in range(76, 512, 4) if u32(data, i) < self.nsectors]
        # These small files should fit in the header DIFAT, fail closed otherwise.
        need(u32(data, 72) == 0, "extended DIFAT not supported by bounded inspector")
        need(len(fat_ids) == u32(data, 44) and fat_ids, "FAT sector count mismatch")
        self.fat = list(struct.unpack("<" + "I" * (len(fat_ids) * self.sec // 4), b"".join(self.sector(i) for i in fat_ids)))
        directory = self.regular(u32(data, 48))
        self.entries = []
        for offset in range(0, len(directory), 128):
            chunk = directory[offset:offset + 128]
            if len(chunk) < 128:
                break
            nlen = u16(chunk, 64)
            name = chunk[:max(0, nlen - 2)].decode("utf-16le", errors="strict") if 2 <= nlen <= 64 and not nlen % 2 else ""
            self.entries.append({"name": name, "type": chunk[66], "left": u32(chunk, 68), "right": u32(chunk, 72),
                                 "child": u32(chunk, 76), "start": u32(chunk, 116), "size": struct.unpack_from("<Q", chunk, 120)[0]})
        need(self.entries and self.entries[0]["type"] == 5, "missing root")
        root = self.entries[0]
        self.mini = self.regular(root["start"], root["size"])
        mf_count = u32(data, 64)
        mf_data = self.regular(u32(data, 60), mf_count * self.sec) if mf_count else b""
        self.mfat = list(struct.unpack("<" + "I" * (len(mf_data) // 4), mf_data))

    def sector(self, sid):
        need(0 <= sid < self.nsectors, "sector outside container")
        offset = (sid + 1) * self.sec
        return self.data[offset: offset + self.sec]

    @staticmethod
    def chain(start, fat, limit):
        seen = set()
        i = start
        while i != END:
            need(0 <= i < len(fat) and i not in seen and len(seen) < limit, "invalid or cyclic allocation chain")
            seen.add(i)
            yield i
            i = fat[i]

    def regular(self, start, size=None):
        if size == 0:
            return b""
        raw = b"".join(self.sector(i) for i in self.chain(start, self.fat, self.nsectors))
        if size is not None:
            need(size <= len(raw), "stream truncated")
            return raw[:size]
        return raw

    def children(self, storage):
        ids = []
        seen = set()

        def walk(i):
            if i == FREE:
                return
            need(i < len(self.entries) and i not in seen, "invalid directory tree")
            seen.add(i)
            item = self.entries[i]
            walk(item["left"])
            ids.append(item)
            walk(item["right"])
        walk(storage["child"])
        return ids

    def stream(self, entry):
        size = entry["size"]
        need(entry["type"] == 2 and size <= MAX, "invalid stream")
        if not size:
            return b""
        if size >= self.cutoff:
            return self.regular(entry["start"], size)
        raw = b"".join(self.mini[i * self.msec:(i + 1) * self.msec] for i in self.chain(entry["start"], self.mfat, len(self.mfat)))
        need(len(raw) >= size, "mini stream truncated")
        return raw[:size]


def paragraphs(data):
    offset = 0
    result = []
    while offset < len(data):
        need(offset + 4 <= len(data), "short record header")
        head = u32(data, offset)
        offset += 4
        tag, size = head & 0x3FF, head >> 20
        if size == 0xFFF:
            need(offset + 4 <= len(data), "short extended record")
            size = u32(data, offset)
            offset += 4
        need(offset + size <= len(data), "record overrun")
        raw = data[offset:offset + size]
        offset += size
        if tag == 67:
            # HWP control codes can use embedded non-text payloads. This is
            # conservative headings inspection only, not lossless conversion.
            text = raw.decode("utf-16le", errors="replace")
            text = "".join(c if c.isprintable() else " " for c in text)
            result.append(re.sub(r"\s+", " ", text).strip())
    return result


def inspect(path):
    data = path.read_bytes()
    info = {"filename": path.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "status": "UNVERIFIED", "scope": "local source inspection only; no RAG or redistributable text"}
    try:
        cfb = CFB(data)
        roots = {r["name"]: r for r in cfb.children(cfb.entries[0])}
        head = cfb.stream(roots["FileHeader"])
        need(head.startswith(b"HWP Document File") and len(head) >= 40, "not HWP 5 FileHeader")
        flags = u32(head, 36)
        info["format_version"] = ".".join(map(str, reversed(head[32:36])))
        info["compressed"] = bool(flags & 1)
        need(not flags & (2 | 4 | 16 | 256 | 1024), "protected, distributed or DRM HWP: not processed")
        sections = sorted((e for e in cfb.children(roots["BodyText"]) if re.fullmatch(r"Section\d+", e["name"])), key=lambda e: int(e["name"][7:]))
        need(sections, "missing body sections")
        paras = []
        for sec in sections:
            raw = cfb.stream(sec)
            if flags & 1:
                decomp = zlib.decompressobj(-15)
                raw = decomp.decompress(raw, MAX + 1)
                need(len(raw) <= MAX and decomp.eof and not decomp.unconsumed_tail, "invalid or oversized compressed section")
            paras.extend(paragraphs(raw))
        headings = []
        for t in paras:
            # Do not store entire body, names, blank form data or contract terms.
            match = re.match(r"^[^\uAC00-\uD7A3\d]{0,12}제\s*(\d+)\s*조\s*(?:의\s*(\d+)\s*)?[（(]\s*([^）)\r\n]{1,95})[）)]", t)
            if match:
                item = {"article": int(match.group(1)), "branch": int(match.group(2) or 0), "heading": match.group(3).strip()}
                if item not in headings:
                    headings.append(item)
        info.update(status="LOCAL_CONTAINER_AND_BODY_READ" if headings else "BODY_READ_NO_HEADING_MATCH",
                    body_sections=len(sections), text_paragraph_records=len(paras), detected_headings=headings)
    except (ValueError, KeyError, UnicodeError, struct.error, zlib.error) as exc:
        info.update(status="UNVERIFIED", error=type(exc).__name__, reason=str(exc))
    return info


def main():
    downloads = Path.home() / "Downloads"
    rows = [inspect(downloads / name) for name in NAMES]
    output = Path(__file__).resolve().with_name("standard_contract_inventory.json")
    output.write_text(json.dumps({"documents": rows, "rights_status": "UNCONFIRMED_FOR_RAG_AND_ADAPTATION", "official_binary_comparison": "not yet performed"}, ensure_ascii=False, indent=2), encoding="utf-8")
    for row in rows:
        print(row["filename"], row["status"], len(row.get("detected_headings", [])))
    print(output)


if __name__ == "__main__":
    main()
