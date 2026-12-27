"""Offline comparison of the six supplied HWP files with pinned association ZIPs."""
import argparse
import io
import struct
from pathlib import Path
import zipfile
import zlib

import legal_kb as kb
from tools import inspect_hwp_sources as hwp

# Archive filenames are the identifiers published at sw.or.kr, board 292, post 47737.
ARCHIVES = (
    ("09e1bf97-650a-489e-8134-0e94dce44651.zip", "34b8988c2a3ebb28407f6bd45e70a370c101a14997d71c844af46d6251f641e7"),
    ("8b8625b4-8cad-4ab1-aae1-a892a08206c5.zip", "46cb9f12bc99a11f712683923d179c11fb7ea5f56af14022579d14702cc89619"),
)
# Map by verified archive member digest, not by order or the attachment number.
PAIRS = (
    ("69af164e862cc28c45a9ea96f429f6e9edf5ec2b424917c452d89805d3fcf26f", None),
    ("02f2367861b62c74efd72ada783ec710d346b8708e5955eb61838d36de094b13", None),
    ("530d2afd24998b6ef1a880f9205a584eab85bd2d394db2bbec3a05f8bdac3dcf", None),
    ("b1aaa53b4bca8b758ba5e007656c67e709e8504ddee212e99edfc60910aef40b",
     "1014ccba6f199c3d174a7043cdd8e4211a13932a49ee67908a6a5c2b4d4b2685"),
    ("ba69cf0c5c90efaa41e2667292d5134b87cf66c37783beaf565ebc3ea2cb2c39", None),
    ("3c4b9205c5aa9de1c7525c6603815389a7bbdffe3c6f02f2e1ca05935b7d2c47",
     "e2afb2e35b3d4bc9e3eae3d147d8204dfb4987a10d152a06ec8f55cdde8f985b"),
)


def pinned(path, expected):
    with path.open("rb") as stream:
        data = stream.read(400001)
    kb.need(len(data) <= 400000 and kb.digest(data) == expected, "UNREVIEWED_INPUT")
    return data


def body_records(data):
    cfb = hwp.CFB(data)
    roots = {e["name"]: e for e in cfb.children(cfb.entries[0])}
    head = cfb.stream(roots["FileHeader"])
    kb.need(head.startswith(b"HWP Document File") and hwp.u32(head, 36) & 0x517 == 1,
            "UNSUPPORTED_HWP")
    sections = cfb.children(roots["BodyText"])
    kb.need(len(sections) == 1 and sections[0]["name"] == "Section0", "UNEXPECTED_SECTIONS")
    inflater = zlib.decompressobj(-15)
    raw = inflater.decompress(cfb.stream(sections[0]), hwp.MAX + 1)
    kb.need(inflater.eof and len(raw) <= hwp.MAX and not inflater.unconsumed_tail, "INVALID_DEFLATE")
    kb.need(inflater.unused_data == struct.pack("<II", zlib.crc32(raw), len(raw)), "HWP_CRC_OR_SIZE")
    offset = 0
    records = []
    while offset < len(raw):
        start = offset
        header = hwp.u32(raw, offset)
        offset += 4
        size = header >> 20
        if size == 4095:
            size = hwp.u32(raw, offset)
            offset += 4
        offset += size
        kb.need(offset <= len(raw), "INVALID_RECORD")
        records.append((header & 1023, raw[start:offset]))
    return records


def compare(left, right):
    kb.need([tag for tag, _ in left] == [tag for tag, _ in right], "STRUCTURE_CHANGED")
    text_count = sum(tag == 67 for tag, _ in left)
    kb.need(text_count > 0, "MISSING_TEXT")
    changed = [a[0] for a, b in zip(left, right) if a != b]
    kb.need(67 not in changed, "TEXT_CHANGED")
    return {"matchingTextRecords": text_count, "differentRecordTags": changed}


def audit(folder, archives):
    members = {}
    for filename, digest in ARCHIVES:
        with zipfile.ZipFile(io.BytesIO(pinned(archives / filename, digest))) as z:
            for info in z.infolist():
                kb.need(0 < info.file_size <= 200000, "ARCHIVE_MEMBER_SIZE")
                data = z.read(info)
                key = kb.digest(data)
                kb.need(key not in members, "DUPLICATE_MEMBER")
                members[key] = data
    kb.need(set(members) == {other or local for local, other in PAIRS}, "UNEXPECTED_MEMBERS")
    rows = []
    for filename, (local, other) in zip(hwp.NAMES, PAIRS, strict=True):
        source = pinned(folder / filename, local)
        reference = members[other or local]
        rows.append({"file": filename, "localSha256": local, "referenceSha256": other or local,
                     "sameFile": source == reference,
                     **compare(body_records(source), body_records(reference))})
    return {"status": "ARCHIVE_COMPARISON_ONLY", "allowRag": False, "forms": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--forms", type=Path, required=True)
    parser.add_argument("--archives", type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.forms, args.archives)
    for i, row in enumerate(report["forms"], 1):
        print(i, row["sameFile"], row["matchingTextRecords"], row["differentRecordTags"])
    print(report["status"], "RAG disabled")
