#!/usr/bin/env python3
"""Inspect first/last-frame clips and stream-copy an ordered silent MP4.

Requires Python 3, Pillow, ffmpeg and ffprobe. No network or application edits.
Existing media and inspection outputs are never overwritten.
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


FFMPEG = None
FFPROBE = None
PROBE_CACHE_DIR = None


def run(argv):
    result = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(result.stderr.decode('utf-8', errors='replace')[-6000:])
    return result.stdout


def executable(name, explicit):
    selected = explicit or os.environ.get('CHAIN_MEDIA_' + name.upper()) or os.environ.get(name.upper())
    candidates = [selected] if selected else [name, str(Path.home() / '.local/bin' / name)]
    for candidate in candidates:
        found = shutil.which(os.path.expanduser(candidate))
        if found:
            return found
    raise ValueError('Cannot find %s; set --%s or CHAIN_MEDIA_%s' % (name, name, name.upper()))


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def require_new(paths):
    for path in paths:
        if path.exists() or path.is_symlink():
            raise ValueError('Refusing to overwrite: ' + str(path))


def save_json(path, value):
    with path.open('x', encoding='utf-8') as output:
        json.dump(value, output, ensure_ascii=False, indent=2)
        output.write('\n')


def probe(path):
    # Key verified decode results by file contents, not just path/mtime.
    digest = sha256(path) if PROBE_CACHE_DIR else None
    cache = Path(PROBE_CACHE_DIR) / (digest + '.json') if digest else None
    data = None
    if cache and cache.exists():
        try:
            saved = json.loads(cache.read_text(encoding='utf-8'))
            if saved.get('schema') == 1 and saved.get('source_sha256') == digest:
                data = saved['data']
                if not data.get('frames') or not data.get('streams'):
                    data = None
        except (ValueError, KeyError, TypeError):
            data = None
    if data is None:
        # Count frames and collect timestamps in the same decode pass.
        data = json.loads(run([FFPROBE, '-v', 'error', '-count_frames', '-show_streams',
                               '-show_frames', '-show_entries',
                               'frame=media_type,best_effort_timestamp_time:stream:format',
                               '-show_data_hash', 'sha256', '-show_format', '-of', 'json', str(path)]))
        if cache:
            if sha256(path) != digest:
                raise ValueError('Input changed during probe: ' + str(path))
            cache.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=cache.parent,
                                             delete=False) as output:
                json.dump({'schema': 1, 'source_sha256': digest, 'data': data}, output)
                temporary = Path(output.name)
            temporary.replace(cache)
    stream = next((s for s in data['streams'] if s['codec_type'] == 'video'), None)
    if stream is None:
        raise ValueError('No video stream: ' + str(path))
    rates = (stream.get('avg_frame_rate'), stream.get('r_frame_rate'))
    fps = next((float(Fraction(r)) for r in rates if r and r != '0/0' and Fraction(r) > 0), 0)
    frames = int(stream['nb_read_frames'])
    if stream.get('duration_ts') is not None:
        duration = float(int(stream['duration_ts']) * Fraction(stream['time_base']))
    else:
        duration = float(stream.get('duration') or data['format']['duration'])
    if fps <= 0 or frames < 1 or not math.isfinite(duration) or duration <= 0:
        raise ValueError('Invalid frame count, frame rate or duration: ' + str(path))
    facts = {'width': stream['width'], 'height': stream['height'], 'fps': fps,
             'frames': frames, 'duration_seconds': duration,
             'audio_streams': sum(s['codec_type'] == 'audio' for s in data['streams'])}
    return data, stream, facts


def mismatch(facts, width=None, height=None, duration=None, tolerance=0.15):
    issues = []
    for field, expected in (('width', width), ('height', height)):
        if expected is not None and facts[field] != expected:
            issues.append('%s %s; expected %s' % (field, facts[field], expected))
    if duration is not None and abs(facts['duration_seconds'] - duration) > tolerance:
        issues.append('Duration %.6fs; expected %.6fs (+/- %.3fs)' %
                      (facts['duration_seconds'], duration, tolerance))
    return issues


def extract_frame(source, index, target):
    # Decode in order and select the zero-based frame; never approximate with seeking.
    # Disable autorotation so the lossless PNG keeps the encoded pixel dimensions.
    run([FFMPEG, '-hide_banner', '-loglevel', 'error', '-n', '-noautorotate', '-i', str(source),
         '-map', '0:v:0', '-vf', 'select=eq(n\\,%d)' % index,
         '-fps_mode', 'vfr', '-frames:v', '1', '-an', str(target)])


def frame_times(source, count, data=None):
    if data is None:
        data = json.loads(run([FFPROBE, '-v', 'error', '-select_streams', 'v:0',
                               '-show_frames', '-show_entries', 'frame=best_effort_timestamp_time',
                               '-of', 'json', str(source)]))
    times = [float(f['best_effort_timestamp_time']) for f in data['frames']
             if f.get('media_type', 'video') == 'video']
    if len(times) != count or not all(math.isfinite(t) for t in times):
        raise ValueError('Cannot verify decoded frame timestamps')
    if any(b < a for a, b in zip(times, times[1:])):
        raise ValueError('Decoded presentation timestamps are not monotonic')
    return [t - times[0] for t in times]


def extract_frames(source, entries, out):
    """Extract the exact selected indices in one pass; never seek approximately."""
    indices = sorted({entry['frame_index'] for entry in entries})
    select = 'select=' + '+'.join('eq(n\\,%d)' % index for index in indices)
    with tempfile.TemporaryDirectory(prefix='.frames-', dir=out) as directory:
        pattern = str(Path(directory) / 'frame_%03d.png')
        run([FFMPEG, '-hide_banner', '-loglevel', 'error', '-n', '-noautorotate',
             '-i', str(source), '-map', '0:v:0', '-vf', select, '-fps_mode', 'vfr',
             '-frames:v', str(len(indices)), '-an', pattern])
        files = {index: Path(directory) / ('frame_%03d.png' % (i + 1))
                 for i, index in enumerate(indices)}
        for entry in entries:
            with Path(entry['file']).open('xb') as target:
                target.write(files[entry['frame_index']].read_bytes())


def contact_sheet(entries, target):
    tw, th, gap, caption = 240, 360, 12, 28
    sheet = Image.new('RGB', (3 * tw + 4 * gap, 2 * (th + caption) + 3 * gap), '#1a1614')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    resampling = getattr(Image, 'Resampling', Image).LANCZOS
    for i, entry in enumerate(entries):
        with Image.open(entry['file']) as image:
            preview = image.convert('RGB')
            preview.thumbnail((tw, th), resampling)
        x, y = gap + (i % 3) * (tw + gap), gap + (i // 3) * (th + caption + gap)
        sheet.paste(preview, (x + (tw - preview.width) // 2, y))
        label = ('LAST ' if i == 5 else '') + '%.3fs / frame %d' % (entry['seconds'], entry['frame_index'])
        draw.text((x, y + th + 5), label, fill='#e9dfcf', font=font)
    with target.open('xb') as output:
        sheet.save(output, format='JPEG', quality=92, subsampling=0)


def finish_clip(args):
    source = Path(args.input).resolve(strict=True)
    out = Path(args.out_dir).resolve() if args.out_dir else source.parent / 'qc' / source.stem
    tail, contact = out / 'actual_last_frame.png', out / 'contact_sheet.jpg'
    samples = [out / ('frame_%02d.png' % n) for n in range(5)]
    require_new([tail, contact, out / 'probe.json', out / 'report.json'] + samples)
    before = sha256(source)
    data, _, facts = probe(source)
    times = frame_times(source, facts['frames'], data)
    issues = mismatch(facts, args.width, args.height, args.duration, args.tolerance)
    out.mkdir(parents=True, exist_ok=True)
    save_json(out / 'probe.json', data)
    entries = []
    for n, target in enumerate(samples):
        index = min(range(len(times)), key=lambda i: abs(times[i] - times[-1] * n / 5))
        entries.append({'file': str(target), 'frame_index': index, 'seconds': times[index]})
    entries.append({'file': str(tail), 'frame_index': facts['frames'] - 1, 'seconds': times[-1]})
    extract_frames(source, entries, out)
    with Image.open(tail) as image:
        if image.size != (facts['width'], facts['height']):
            raise RuntimeError('Last-frame extraction changed dimensions')
    contact_sheet(entries, contact)
    after = sha256(source)
    if before != after:
        issues.append('Input SHA-256 changed during inspection')
    report = {'input': str(source), 'source_sha256': before, 'source_sha256_after': after,
              'source_unchanged': before == after, 'facts': facts,
              'validation_passed': not issues, 'issues': issues,
              'last_frame': str(tail), 'last_frame_index_zero_based': facts['frames'] - 1,
              'last_frame_sha256': sha256(tail), 'contact_sheet': str(contact),
              'sample_frames': entries, 'probe_json': str(out / 'probe.json')}
    save_json(out / 'report.json', report)
    print(json.dumps(report, ensure_ascii=False))
    return 0 if not issues else 2


def concat_quote(path):
    value = str(path)
    if '\n' in value or '\r' in value:
        raise ValueError('Concat list cannot represent a path containing a newline')
    return "'" + value.replace("'", "'\\''") + "'"


def assemble(args):
    sources = [Path(p).resolve(strict=True) for p in args.inputs]
    target = Path(args.output).resolve()
    if target in sources:
        raise ValueError('Output cannot be an input clip')
    listing = target.with_suffix('.concat.txt')
    probe_path, report_path = target.with_suffix('.probe.json'), target.with_suffix('.report.json')
    require_new([target, listing, probe_path, report_path])
    if any(p in sources for p in (listing, probe_path, report_path)):
        raise ValueError('An auxiliary output would overwrite an input')
    hashes = [sha256(p) for p in sources]
    checks = [probe(p) for p in sources]
    keys = ('codec_name', 'profile', 'codec_tag_string', 'width', 'height', 'pix_fmt',
            'sample_aspect_ratio', 'r_frame_rate', 'time_base', 'extradata_hash',
            'color_range', 'color_space', 'color_transfer', 'color_primaries')
    signature = tuple(checks[0][1].get(k) for k in keys)
    if any(tuple(s.get(k) for k in keys) != signature for _, s, _ in checks):
        raise ValueError('Video encoding parameters differ; no re-encoding performed')
    for source, (_, _, facts) in zip(sources, checks):
        issues = mismatch(facts, args.width, args.height, args.clip_duration, args.tolerance)
        if issues:
            raise ValueError(str(source) + ': ' + '; '.join(issues))
    expected_frames = sum(f['frames'] for _, _, f in checks)
    expected_duration = sum(f['duration_seconds'] for _, _, f in checks)
    # Explicit video durations avoid gaps caused by longer audio tracks in source containers.
    text = ''.join('file %s\nduration %.12f\n' % (concat_quote(p), f['duration_seconds'])
                   for p, (_, _, f) in zip(sources, checks))
    target.parent.mkdir(parents=True, exist_ok=True)
    with listing.open('x', encoding='utf-8') as output:
        output.write(text)
    run([FFMPEG, '-hide_banner', '-loglevel', 'error', '-n', '-f', 'concat', '-safe', '0',
         '-i', str(listing), '-map', '0:v:0', '-c:v', 'copy', '-an',
         '-movflags', '+faststart', str(target)])
    data, _, facts = probe(target)
    issues = mismatch(facts, args.width, args.height, expected_duration,
                      max(0.002, 1 / facts['fps']))
    if args.duration is not None:
        issues += mismatch(facts, duration=args.duration, tolerance=args.tolerance)
    if facts['frames'] != expected_frames:
        issues.append('Output frame count differs from sum of input frames')
    if facts['audio_streams']:
        issues.append('Unexpected audio stream')
    after = [sha256(p) for p in sources]
    if hashes != after:
        issues.append('Input SHA-256 changed during assembly')
    save_json(probe_path, data)
    report = {'output': str(target), 'inputs_in_order': [str(p) for p in sources],
              'input_checks': [{'file': str(p), 'sha256': h, 'sha256_after': a, 'facts': f}
                               for p, h, a, (_, _, f) in zip(sources, hashes, after, checks)],
              'sources_unchanged': hashes == after,
              'method': 'video stream copy, no transitions, no audio', 'facts': facts,
              'expected_frame_count': expected_frames, 'expected_duration_seconds': expected_duration,
              'validation_passed': not issues, 'issues': issues, 'sha256': sha256(target),
              'probe_json': str(probe_path), 'concat_list': str(listing)}
    save_json(report_path, report)
    print(json.dumps(report, ensure_ascii=False))
    return 0 if not issues else 2


def main():
    global FFMPEG, FFPROBE, PROBE_CACHE_DIR
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffmpeg', help='Executable path; otherwise CHAIN_MEDIA_FFMPEG/FFMPEG, PATH, ~/.local/bin')
    parser.add_argument('--ffprobe', help='Executable path; otherwise CHAIN_MEDIA_FFPROBE/FFPROBE, PATH, ~/.local/bin')
    parser.add_argument('--probe-cache-dir', help='Reuse decoded checks by SHA-256; changed files are rechecked')
    sub = parser.add_subparsers(dest='command', required=True)
    finish = sub.add_parser('finish-clip', help='Extract actual last frame plus six-image QC sheet')
    finish.add_argument('input')
    finish.add_argument('--out-dir')
    join = sub.add_parser('assemble', help='Stream-copy compatible clips in the supplied order; discard audio')
    join.add_argument('--output', required=True)
    join.add_argument('--clip-duration', type=float, help='Optional expected duration of each input')
    join.add_argument('inputs', nargs='+')
    for command in (finish, join):
        command.add_argument('--duration', type=float, help='Optional expected clip/output duration in seconds')
        command.add_argument('--width', type=int, help='Optional expected width')
        command.add_argument('--height', type=int, help='Optional expected height')
        command.add_argument('--tolerance', type=float, default=0.15, help='Expected-duration tolerance (default .15s)')
    args = parser.parse_args()
    for name in ('duration', 'clip_duration', 'width', 'height', 'tolerance'):
        value = getattr(args, name, None)
        if value is not None and (not math.isfinite(value) or value <= 0):
            parser.error('--%s must be positive and finite' % name.replace('_', '-'))
    FFMPEG, FFPROBE = executable('ffmpeg', args.ffmpeg), executable('ffprobe', args.ffprobe)
    PROBE_CACHE_DIR = Path(args.probe_cache_dir).resolve() if args.probe_cache_dir else None
    return finish_clip(args) if args.command == 'finish-clip' else assemble(args)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        sys.exit(1)
