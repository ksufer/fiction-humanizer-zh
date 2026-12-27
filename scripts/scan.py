"""查找中文故事、剧本里值得回读的句式位置。只读 UTF-8 文件，不推断作者。"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

# 取相邻的小范围用于导航。数值不参与作品质量评定。
NEAR = 450
PATTERNS = {
    "先否定再解释": r"不是[^。！？，；：、“”\n]{1,18}[，。](?:而)?是",
    "并列否定": r"没有[^。！？，；：、“”\n]{1,14}，(?:也)?没有",
    "数台词字数": r"(?:短短|简简单单|[这那])?[一两二三四五六七八九十]个字",
    "停顿与等待": r"顿了顿|停了停|(?:停顿|停|顿|愣|笑)了一下|看了很久|(?:站|看|沉默)了一会儿|没(?:有)?说话",
    "计时": r"(?:沉默|停顿|停|过|足足等)了?[零一二两三四五六七八九十几半\d]+秒",
    "身体反应": r"指[尖节]|喉结|瞳孔|睫毛|下颌|嘴角|眼底|呼吸一滞|攥紧了?拳",
    "相似与比喻": r"像一[只个张把根块条滴道团件层缕颗扇片阵枚场口堵幅盏座面段股粒声]|仿佛|宛如|犹如",
    "解释感悟": r"(?:终于|忽然|突然|这才|此刻才|那一刻才)(?:真正)?(?:明白|懂得|意识到|懂了)",
    "结尾预告": r"(?:好戏|故事|危机|较量|考验|噩梦)[，才刚正]{0,5}开始|命运的齿轮|他们?不知道的是|谁也没(?:有)?想到",
}
RULES = [(label, re.compile(pattern)) for label, pattern in PATTERNS.items()]
SENTENCE = re.compile(r"[^。！？!?…\n]+(?:[。！？!?…]+[”’」』]?|$)")
SHORT = re.compile(r"[“「『]?[\u4e00-\u9fff]{1,5}[。？！…]+[”」』]?")


def location(path, line, column, quote):
    return dict(file=str(path), line=line, column=column, text=quote)


def scan(paths):
    files, repeats = [], defaultdict(list)
    for path in paths:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        hits, short = defaultdict(list), []
        offset = 0
        for number, line in enumerate(lines, 1):
            if not line.strip():
                offset += 1
                continue
            for label, pattern in RULES:
                for m in pattern.finditer(line):
                    loc = location(path, number, m.start() + 1, m.group())
                    hits[label].append((offset + m.start(), loc))
            if SHORT.fullmatch(line.strip()):
                short.append(location(path, number, len(line) - len(line.lstrip()) + 1, line.strip()))
            else:
                short = []
            if len(short) == 3:
                hits["连续短行"].append((offset, short[0]))
                short = []
            for m in SENTENCE.finditer(line):
                quote = m.group().strip()
                if 7 <= len(quote) <= 100 and len(re.findall(r"[\u4e00-\u9fff]", quote)) >= 6:
                    repeats[quote].append(location(path, number, line.index(quote, m.start()) + 1, quote))
            offset += len(line) + 1
        categories = []
        for label, items in hits.items():
            # 相邻两处都保留。孤立的常用词只在 JSON 明细中显示。
            close = set()
            for i in range(1, len(items)):
                if items[i][0] - items[i-1][0] <= NEAR:
                    close.update([i-1, i])
            if label == "连续短行":
                close.update(range(len(items)))
            categories.append(dict(label=label, count=len(items),
                                   nearby=[items[i][1] for i in sorted(close)],
                                   hits=[loc for _, loc in items]))
        files.append(dict(file=str(path), lines=len(lines), groups=categories))
    return dict(files=files, repeated=[group for group in repeats.values() if len(group) > 1])


def display(data):
    print("供回读的原文位置。结合人物、节奏和线索判断是否保留。")
    for item in data["files"]:
        print(f'\n{item["file"]}（{item["lines"]} 行）')
        groups = [g for g in item["groups"] if g["nearby"]]
        if not groups:
            print("未找到相邻的同类写法或连续短行。")
        for g in groups:
            shown = "、".join(f'第{x["line"]}行「{x["text"]}」' for x in g["nearby"][:5])
            print(f'{g["label"]}  共 {g["count"]} 处  {shown}')
    if data["repeated"]:
        print("\n重复原句（含可能的复沓、台词或场景标记）")
        for items in sorted(data["repeated"], key=len, reverse=True)[:12]:
            where = "、".join(f'{x["file"]} 第{x["line"]}行' for x in items[:4])
            print(f'{items[0]["text"]}  共 {len(items)} 处  {where}')
    print("\n默认只列部分位置，完整匹配与行列号用 --json。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path, help="按顺序输入一个或多个文本文件")
    parser.add_argument("--json", action="store_true", help="输出全部位置，行列从 1 开始")
    args = parser.parse_args()
    try:
        paths = list(dict.fromkeys(p.resolve(strict=True) for p in args.paths))
        data = scan(paths)
    except (OSError, UnicodeError, ValueError) as exc:
        parser.error(f"无法读取，请检查文件路径和 UTF-8 编码。{exc}")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.json:
        print(json.dumps(data, ensure_ascii=False))
    else:
        display(data)


if __name__ == "__main__":
    main()
