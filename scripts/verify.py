"""比较原稿和改稿。只检查指定的文字约束，报告需要人回读的行。"""
import argparse
from collections import Counter
from itertools import zip_longest
from pathlib import Path
import re
import sys


def last_line(text):
    """末行是整句，或角色标记后的一句。只去掉外层引号。"""
    lines = text.rstrip().splitlines()
    if not lines:
        return ""
    s = lines[-1].strip()
    for left, right in (("“", "”"), ("「", "」"), ("『", "』"), ('"', '"')):
        if s.endswith(right) and left in s[:-1]:
            return s[:-1].rsplit(left, 1)[1]
    return re.split("[：:]", s, maxsplit=1)[-1].strip()


def inspect(source, result, keep, only, last):
    errors = []
    if source.strip() and not result.strip():
        errors.append("改稿为空")
    for part in keep:
        if not part or part not in source:
            errors.append(f"原稿中找不到指定片段「{part}」")
        elif source.count(part) != result.count(part):
            errors.append(f"指定片段「{part}」的次数从 {source.count(part)} 变为 {result.count(part)}")
    if last is not None and (not last or last_line(result) != last):
        errors.append(f"末行原话和要求不符，实际读到「{last_line(result)}」")
    if only:
        before, after = source.splitlines(), result.splitlines()
        if any(n < 1 or n > len(before) for n in only):
            errors.append("可改行号超出原稿范围")
        if len(before) != len(after):
            errors.append(f"原稿 {len(before)} 行，改稿 {len(after)} 行")
        changes = [str(n) for n, (a, b) in enumerate(zip_longest(before, after), 1)
                   if n not in only and a != b]
        if changes:
            errors.append("指定范围外有变动，行号 " + "、".join(changes[:15]))
    return errors


def measures(s):
    # 只给出复核线索。删去无用的计时等也会产生差异。
    return Counter(re.findall(
        r"\d+(?:[.:：点]\d+)?(?:年|月|日|岁|元|点|分|秒|个)?|"
        r"[零〇一二三四五六七八九十百千万两半]+(?:年|月|日|岁|元|点|分钟|秒|件|颗|个)|"
        r"周[一二三四五六日天]", s))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="UTF-8 原稿")
    parser.add_argument("result", type=Path, help="UTF-8 改稿")
    parser.add_argument("--keep", action="append", default=[], help="须逐字保留的原文片段，可多次指定")
    parser.add_argument("--only", nargs="+", type=int, help="只允许改动的行号，空行也计，首行为 1")
    parser.add_argument("--last", help="末行整句台词，含标点，不含角色名和外层引号")
    args = parser.parse_args()
    try:
        src, dst = [p.read_text(encoding="utf-8-sig") for p in (args.source, args.result)]
    except (OSError, UnicodeError) as exc:
        parser.error(f"请检查路径和 UTF-8 编码。{exc}")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    errors = inspect(src, dst, args.keep, set(args.only or []), args.last)
    for e in errors:
        print(e)
    a, b = measures(src), measures(dst)
    for name, missing in (("减少", a-b), ("增加", b-a)):
        if missing:
            print(f"请回读，数量或时间写法{name}  " + "、".join(list(missing)[:24]))
    if not args.keep and not args.only and args.last is None:
        print("未指定逐字片段或行号。仅比较非空和数量提示。")
    print("请另核对说话人、事件顺序、动作归属和未揭晓的信息。")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
