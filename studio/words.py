#!/usr/bin/env python3
"""Переводит слова из whisper-cli (-ml 1 -sow -oj) в вид, который понимает ghost-editor.

words.py <whisper.json> <raw.json>
"""
import json
import sys


def convert(d):
    words = []
    for x in d["transcription"]:
        w, a, b = x["text"].strip(), x["offsets"]["from"] / 1000, x["offsets"]["to"] / 1000
        if not w or (w[0] in "[(" and w[-1] in "])"):          # пометки вроде [музыка]
            continue
        if words and not any(c.isalnum() for c in w):            # знак препинания отдельным куском
            words[-1]["word"] += w
            words[-1]["end"] = max(words[-1]["end"], b)
            continue
        if words and a < words[-1]["end"]:
            a = words[-1]["end"]
        words.append({"word": w, "start": round(a, 3), "end": round(max(b, a + .06), 3)})
    segments, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        gap = words[i + 1]["start"] - w["end"] if i + 1 < len(words) else 9
        if w["word"][-1] in ".!?…" or gap > .7 or len(cur) >= 16:
            segments.append({"text": " ".join(x["word"] for x in cur), "start": cur[0]["start"], "end": cur[-1]["end"], "words": cur})
            cur = []
    return {"segments": segments}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    out = convert(json.load(open(sys.argv[1], encoding="utf-8")))
    if not out["segments"]:
        sys.exit("Речь не найдена: проверьте звук и язык")
    json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for s in out["segments"]:
        print(f"{s['start']:7.2f} {s['end']:7.2f}  {s['text']}")
