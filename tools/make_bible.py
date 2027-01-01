"""Turns the Berean Standard Bible's USFM files into the small files in bible/.

    git clone https://github.com/ethnosdev/bsb
    python tools/make_bible.py bsb/database_builder/bsb_usfm

Those are the Berean team's files from https://berean.bible/downloads.htm, which would work too.
The text is in the public domain (https://berean.bible/licensing.htm) and the wording is unchanged.
Each chapter is a list of blocks: [style, text, text, ...]. A number in a block is a verse number.
Styles: s heading, d psalm title, p paragraph, q1 to q3 lines of poetry, l1 and l2 lists, b a gap.
Translators' footnotes, cross references and marks for added words are left out.
"""
import json, pathlib, re, sys

CODES = ("GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN "
         "HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI "
         "2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV").split()
STYLE = {"p": "p", "m": "p", "lf": "l1", "pc": "p", "s1": "s", "s2": "s", "qa": "s", "d": "d", "q1": "q1",
         "q2": "q2", "qr": "q3", "li1": "l1", "li2": "l2", "b": "b"}
SKIP = {"id", "h", "toc1", "toc2", "toc3", "mt1", "ms", "r", "ref"}

def chapters(text):
    text = re.sub(r"\\f .*?\\f\*", "", text, flags=re.S)
    text = re.sub(r"\\(add|wj|fv)\*", "", text)
    text = re.sub(r"\\(add|wj|fv) ?", "", text)
    out = []
    for mark, rest in re.findall(r"\\([a-z]+\d?)\b ?([^\\]*)", text):
        words = re.sub(r"\s+", " ", rest)
        if mark == "c":
            assert int(words) == len(out) + 1
            out.append([])
        elif mark == "v":
            number, _, words = words.partition(" ")
            if not out[-1] or out[-1][-1][0] in "sb" or out[-1][-1][0] == "d" and len(out[-1][-1]) > 1: out[-1].append(["p"])
            out[-1][-1] += [int(number), words]
        elif mark in STYLE:
            out[-1].append([STYLE[mark]] + ([words] if words.strip() else []))
        else:
            assert mark in SKIP, mark
    for c in out:
        for block in c:
            for i, x in enumerate(block[1:], 1):
                if isinstance(x, str):
                    x = re.sub(r" +([,.;:?!’”])", r"\1", re.sub(r" +", " ", x).replace("’’", ""))
                    # Tidies spacing only: a few spots run together or have a stray space.
                    x = re.sub(r" ?— ?", "—", x.replace("“ ", "“"))
                    x = re.sub(r"([a-z][,.])(?=[A-Za-z])", r"\1 ", x)
                    block[i] = x if i < len(block) - 1 else x.rstrip()
        c[:] = [b for b in c if b[0] == "b" or len(b) > 1]
        while c[-1] == ["b"]: c.pop()
        c[:] = [b for i, b in enumerate(c) if b != ["b"] or i and c[i - 1][0] not in "sb"]
    return out

if __name__ == "__main__":
    source, made = pathlib.Path(sys.argv[1]), pathlib.Path(__file__).resolve().parent.parent / "bible"
    made.mkdir(exist_ok=True)
    for code in CODES:
        [file] = source.glob(f"{code}.usfm")
        body = json.dumps(chapters(file.read_text(encoding="utf-8-sig")), ensure_ascii=False, separators=(",", ":"))
        (made / f"{code}.js").write_text(f'gotBook("{code}",{body})\n', encoding="utf-8")
