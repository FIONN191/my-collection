"""Validate shared transition text, ordered inputs and the delivered copy interaction."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parent / "assets" / "transition.txt"
TEXT = "通用首尾帧提示词.txt"
FIELDS = ("subject", "actor", "role", "zhrole", "character", "zh", "room",
          "prop", "collectible", "car", "title", "label", "film")
# Keep frame references, timing, aspect ratios and action repetition legal.
RULES = {
    "固定角色数量": r"(?:(?<!同)(?:[零一二两三四五六七八九十单双多几\d]+)(?:名|只(?!手|爪|鳍|脚|眼|胳膊)|位(?!置)|个(?!展位|展室|连续镜头|镜头|房间|藏品)|人组|人|头|匹)|[单双](?:狼|人|主角|角色|馆主)|(?:角色|馆主|人物)数量(?:为|是|固定为)?[\d一二两三四五六七八九十]+)|\b(?:one|two|three|four|both|\d+)\s+(?:people|persons?|characters?|actors?|wolves|hosts?|figures?|animals?)\b",
    "固定身份或局部物件": r"成年人物|两位真人|真人演员|粉粥|螺旋桨|钟针|车轮|救护车|摩天轮|发条舞台|双狼|狼兄弟|狼搭档|\b(?:wolves|wolf|porridge|ambulance|propellers?)\b",
    "额外角色或局部动作": r"(?:新增|突然出现|跑进来|加入)(?:了)?(?:路人|新角色|旁观者|助手)|摇尾巴|扇动翅膀|挥动魔杖|发动引擎|驾驶车辆|拉响警笛",
    "未填占位或缩写": r"【[^】]*】|\{[^{}]+\}|\[模板|待填|同上|同前|略写|\.\.\.|…",
}
GENERIC = set("角色 人物 馆主 演员 收藏室 展位 展室 藏品 模型 底座 海报 画面 摄影机 镜头 物件 展台 collection the and with".split())


def norm(text):
    return re.sub(r"[\u200b-\u200f\ufeff]", "", unicodedata.normalize("NFKC", text)).casefold()


def terms(item):
    extra = item.get("transition_terms", [])
    if not isinstance(extra, list) or any(not isinstance(v, str) or not v.strip() for v in extra):
        raise ValueError("transition_terms 应为本展位的别名、道具和场景词数组")
    result = {norm(x.strip()) for x in extra}
    for field in FIELDS:
        value = item.get(field)
        if not isinstance(value, str):
            continue
        for word in re.split(r"[·×/|,，、:：()（）\[\]—]+", norm(value)):
            word = word.strip()
            if word and not word.isnumeric() and word not in GENERIC and (len(word)>1 or re.search("[一-龥]",word)):
                result.add(word)
            result.update(x for x in re.findall("[a-z][a-z'-]{3,}", word) if x not in GENERIC)
            for part in re.findall("[一-龥]+", word):
                result.update(x for x in re.split("[的与及]",part) if len(x)>=2 and x not in GENERIC)
    return result


def contains(text, term):
    if re.search("[a-z]", term):
        return re.search(r"(?<![a-z0-9])"+re.escape(term)+r"(?![a-z0-9])", text)
    return re.sub(r"\s+", "", term) in re.sub(r"\s+", "", text)


def check_prompt(doc):
    items = doc.get("images")
    if not isinstance(items, list) or not items or not all(isinstance(i, dict) for i in items):
        raise ValueError("需要按最终出场顺序排列的 images")
    prompt = doc["video_prompt"] if "video_prompt" in doc else DEFAULT.read_text(encoding="utf-8")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("通用提示词为空")
    prompt = prompt.strip()
    if set(re.findall(r"@[\w-]+",prompt,flags=re.ASCII)) != {"@image1","@image2"}:
        raise ValueError("仅允许且必须包含 @image1 和 @image2")
    text = norm(prompt)
    text = re.sub(r"(?<=[一-龥0-9])\s+(?=[一-龥])", "", text)
    issues = []
    for title,pattern in RULES.items():
        hits = sorted(set(re.findall(pattern,text)))
        if hits:
            issues.append(title+" " + "、".join(hits))
    if not re.search(r"拍肩|轻拍|致意|招呼|对视|交接|点头|tap|greet|nod|eye contact",text):
        issues.append("缺少交接动作")
    if not re.search(r"横移|平移|truck|track|dolly|pan\b|slide",text):
        issues.append("缺少横移运镜")
    if not re.search(r"静止|固定在|不移动|stationary|immobile|remain still|fixed in place",text):
        issues.append("缺少藏品静止约束")
    if not re.search(r"稳定|停留|hold|settle|stable",text):
        issues.append("缺少稳定落幅")
    names = [x.get("src") for x in items]
    if any(not isinstance(s,str) or not s.strip() for s in names):
        raise ValueError("每个展位都需要图片路径 src")
    if len(set(names)) != len(names):
        raise ValueError("展位图片路径重复")
    owned = [terms(item) for item in items]
    matches = {x for group in owned for x in group if contains(text,x)}
    if matches:
        issues.append("通用正文含展位专名 " + "、".join(sorted(matches)))
    pairs = []
    for i,(a,b) in enumerate(zip(names,names[1:])):
        other = matches - owned[i] - owned[i+1]
        if other:
            issues.append(f"{a} → {b} 引用其他展位 " + "、".join(sorted(other)))
        pairs.append({"from":a, "to":b, "start":"original" if i==0 else "previous_decoded_last_frame"})
    if issues:
        raise ValueError("通用转场检查失败\n"+"\n".join(issues))
    return prompt, pairs


def verify(doc, root, page):
    root = root.resolve()
    prompt,pairs = check_prompt(doc)
    txt = root / TEXT
    if txt.exists() and txt.read_text(encoding="utf-8-sig").strip() != prompt:
        raise ValueError(f"{TEXT} 与画廊通用提示词不一致")
    frames = []
    for item in doc["images"]:
        path = (root/item["src"]).resolve()
        if root not in path.parents:
            raise ValueError("图片超出项目目录")
        frames.append({"file":path.name,"sha":hashlib.sha256(path.read_bytes()).hexdigest()})
    data = {"prompt":prompt, "frames":frames, "selectors":doc.get("transition_selectors",{})}
    try:
        result = subprocess.run(["node", str(HERE/"verify_copy.cjs"), str(page.resolve())],
                                input=json.dumps(data), text=True, capture_output=True, timeout=90)
    except subprocess.TimeoutExpired as e:
        raise ValueError("画廊复制验证超时") from e
    if result.returncode:
        raise ValueError("画廊复制验证失败\n"+result.stderr[:1200])
    return {"prompt_sha256":hashlib.sha256(prompt.encode()).hexdigest(),
            "pairs":pairs,"browser":json.loads(result.stdout)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("--html", type=Path, help="自定义页面路径，默认为同目录 gallery.html")
    args = ap.parse_args()
    try:
        root = args.source.resolve().parent
        raw = json.loads(args.source.read_text(encoding="utf-8-sig"))
        report = verify(raw.get("gallery",raw),root,args.html or root/"gallery.html")
        print(json.dumps(report,ensure_ascii=False,indent=2))
    except (ValueError,OSError,KeyError,TypeError,AttributeError) as exc:
        sys.exit(f"未通过，禁止交付或提交生成。{exc}")
