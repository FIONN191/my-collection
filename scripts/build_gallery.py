#!/usr/bin/env python3
"""Build an offline My Collection page from a project gallery.json or manifest.json."""
import argparse
from PIL import Image
from check_transitions import check_prompt, verify
import base64
import html
import json
import re
import sys
import tempfile
from pathlib import Path
from string import Template
from urllib.parse import urlsplit

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "gallery.html"
MARK = '<meta name="generator" content="my-collection/gallery">'
esc = html.escape


def needed(obj, key):
    val = obj.get(key) if isinstance(obj, dict) else None
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"Expected nonempty text for {key}")
    return val.strip()


def platform(info, name):
    title, reason = needed(info, "title"), needed(info, "basis")
    tags = info.get("tags")
    if not re.search(r"Made with @fotor(?!\w)", title) or re.search(r"#\w", title):
        raise ValueError(f"{name} needs Made with @fotor in the title and hashtags only in tags")
    if not (isinstance(tags, list) and 1 <= len(tags) <= 5 and tags[-1] == "#fotor"
            and all(isinstance(t, str) and re.fullmatch(r"#\w+", t) for t in tags)
            and len({t.casefold() for t in tags}) == len(tags)):
        raise ValueError(f"{name} needs 1–5 unique hashtags, ending in #fotor")
    links = []
    for src in info.get("sources", []):
        url = needed(src, "url")
        parsed = urlsplit(url)
        if parsed.scheme not in ("https", "http") or not parsed.netloc:
            raise ValueError(f"Invalid source {url}")
        links.append(f'<a target="_blank" rel="noopener noreferrer" href="{esc(url)}">{esc(needed(src,"label"))}</a>')
    return f"""<article class="platform" aria-label="{name}">
      <div class="row"><h2>{name}</h2><button class="all" data-copy="all">复制整组</button></div>
      <p class="copy-title" lang="en">{esc(title)}</p><p class="copy-tags" lang="en">{esc(' '.join(tags))}</p>
      <div class="tools"><button data-copy="title">复制标题</button><button data-copy="tags">复制标签</button></div>
      <details><summary>热度依据与来源</summary><p>{esc(reason)}</p><div class="refs">{' '.join(links)}</div></details>
      </article>"""


def popularity_panel(root, doc):
    """Verify the running order before writing the gallery. Legacy projects omit ranking."""
    if not doc.get("ranking"):
        return ""
    from rank_appearances import rank, subject

    root = root.resolve()
    rel = Path(needed(doc, "ranking"))
    path = (root / rel).resolve()
    if rel.is_absolute() or root not in path.parents or path.suffix.lower() != ".json":
        raise ValueError("Expected a local ranking JSON inside this project")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    scores = rank(data["rows"])
    by_name = {subject(row): row for row in data["rows"]}
    ordered = [subject(image) for image in doc["images"]]
    if sorted(ordered) != sorted(by_name):
        raise ValueError("Match each image to one ranking subject or actor")
    for name, image in zip(ordered, doc["images"]):
        filename = by_name[name].get("filename")
        if filename and filename != Path(needed(image, "src")).name:
            raise ValueError(f"Check the delivery filename for {name}")
    exception = str(doc.get("order_note") or "").strip()
    if ordered != [r["subject"] for r in scores] and not exception:
        raise ValueError("Image order differs from popularity. Check the sequence and any user-specified positions.")
    means = {r["subject"]: r["weighted_rank"] for r in scores}
    labels = {"ig": "IG 内容量", "ig_views": "IG 播放量", "tt": "TikTok 播放量", "sample": "TikTok 视频样本"}
    columns = [k for k in labels if any((r.get(k) or {}).get("count") is not None for r in data["rows"])]

    def cell(item):
        if not item or item.get("count") is None:
            return '<td aria-label="未取得">—</td>'
        link = needed(item, "url")
        parsed = urlsplit(link)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("Invalid popularity source URL")
        text = esc(str(item.get("display") or format(item["count"], ",")))
        return f'<td><a href="{esc(link)}" target="_blank" rel="noopener noreferrer">{text}</a></td>'

    headings = "".join(f'<th scope="col">{labels[k].replace(" ", "<br>")}</th>' for k in columns)
    lines = []
    for name in ordered:
        values = "".join(cell(by_name[name].get(k)) for k in columns)
        score = "待核实" if means[name] is None else f'{means[name]:.2f}'
        lines.append(f'<tr><th scope="row">{esc(name)}</th>{values}<td>{score}</td></tr>')
    notes = "".join(f"<p>{esc(str(note))}</p>" for note in
                    [data.get("scope"), data.get("name_policy"), exception] if note)
    return f"""<details id="popularity"><summary>IG ＋ TikTok 人气排序</summary>
      <p>{esc(needed(data, "accessed"))} 查询。{esc(needed(data, "method"))}</p>
      <div class="metric-table"><table><thead><tr><th scope="col">人物或藏品</th>{headings}
      <th scope="col">名次<br>均值</th></tr></thead><tbody>{''.join(lines)}</tbody></table></div>
      <p>点击数值查看来源。名次均值越小，顺序越靠前。缺项不计零，单一平台有数据时仅参考该平台。</p>
      {notes}</details>"""


def frame(root, info):
    src = Path(needed(info, "src"))
    path = (root / src).resolve()
    if src.is_absolute() or root not in path.parents:
        raise ValueError(f"Image should be inside this project: {src}")
    with Image.open(path) as image:
        width, height = image.size
        if image.getexif().get(274) in (5, 6, 7, 8):
            width, height = height, width
        if width * 16 != height * 9:
            raise ValueError(f"{src}: expected exact 9:16, got {width}x{height}")
    data = path.read_bytes()
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        mime = "image/webp"
    elif data[:6] in (b"GIF87a", b"GIF89a"):
        mime = "image/gif"
    else:
        raise ValueError(f"Unsupported or invalid image: {src}")
    title, label = esc(needed(info, "title")), esc(needed(info, "label"))
    note = esc(str(info.get("note") or ""))
    details = ""
    if info.get("prompt"):
        prompt = esc(needed(info, "prompt"))
        details = f'<details><summary>首帧图片提示词</summary><p class="prompt-body">{prompt}</p><button class="getprompt" data-prompt>复制图片提示词</button></details>'
    if info.get("source_url"):
        source = needed(info, "source_url")
        parsed = urlsplit(source)
        if parsed.scheme not in ("https", "http") or not parsed.netloc:
            raise ValueError("Invalid image source URL")
        details += f'<small><a href="{esc(source)}" target="_blank" rel="noopener noreferrer">查看资料 ↗</a></small>'
    url = "data:" + mime + ";base64," + base64.b64encode(data).decode("ascii")
    return f"""<figure>
      <button type="button" class="zoom" data-file="{esc(src.name)}" aria-label="放大 {title}">
      <img src="{url}" alt="{label} · {title}" decoding="async"></button>
      <figcaption><strong>{title}</strong><span>{label}</span><small>{note}</small>{details}</figcaption></figure>"""


def build(source, *, customize=None):
    source = Path(source).resolve()
    raw = json.loads(source.read_text(encoding="utf-8-sig"))
    doc = raw.get("gallery", raw)
    images = doc.get("images")
    if not isinstance(images, list) or not images:
        raise ValueError("Provide the final images in running order")
    prompt, pairs = check_prompt(doc)
    paths = [(source.parent / needed(x, "src")).resolve() for x in images]
    if len(set(paths)) != len(paths):
        raise ValueError("An image is listed more than once")
    panels = [platform(doc.get(k), n) for k, n in (("instagram", "Instagram"), ("tiktok", "TikTok"))]
    fields = {k: esc(needed(doc, k)) for k in ("name", "date", "stage")}
    fields.update(video_prompt=esc(prompt), intro=esc(str(doc.get("intro") or "")), count=f"{len(images):02d}",
                  panels="\n".join(panels), popularity=popularity_panel(source.parent, doc),
                  frames="\n".join(frame(source.parent, item) for item in images))
    output = source.parent / "gallery.html"
    if output.is_symlink() or (output.exists() and MARK not in output.read_text(encoding="utf-8")[:1024]):
        raise ValueError("Existing custom gallery.html detected. Integrate into it without replacing it.")
    result = Template(TEMPLATE.read_text(encoding="utf-8")).substitute(fields)
    if customize is not None:
        result = customize(result)
    if MARK not in result[:1024]:
        raise ValueError("Check gallery template metadata")
    # Finish validation before updating a previous generated page.
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".gallery-") as tmp:
        candidate = Path(tmp) / "gallery.html"
        candidate.write_text(result, encoding="utf-8")
        report = verify(doc, source.parent, candidate)
        candidate.replace(output)
    print(f"Verified {len(pairs)} transitions, desktop/mobile copy and frame order. "
          f"Prompt SHA256 {report['prompt_sha256']}", file=sys.stderr)
    return output


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path, help="Path to the project's gallery.json or manifest.json")
    try:
        print(build(ap.parse_args().input.resolve()))
    except (OSError, TypeError, KeyError, ValueError, AttributeError) as exc:
        sys.exit(f"Gallery not written: {exc}")
