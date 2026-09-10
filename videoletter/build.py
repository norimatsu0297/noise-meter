#!/usr/bin/env python3
"""ブラジルへのビデオレターを edl.json から組み立てる。

  python3 build.py --src <素材ディレクトリ> --work <作業ディレクトリ> --out <出力.mp4>

各素材と各カードをまったく同じ規格の中間ファイルに書き出し、最後に無劣化で連結する。
字幕は ASS で日本語＋ポルトガル語を焼き込む。
"""
import argparse
import json
import os
import subprocess
import sys

import cards

W, H = cards.W, cards.H
FPS = "30000/1001"
VOPTS = ["-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
         "-crf", "20", "-preset", "medium", "-r", FPS, "-g", "60",
         "-video_track_timescale", "30000"]
AOPTS = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]

FONT_NAME = "Noto Sans CJK JP"


def run(args):
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode:
        sys.stderr.write(" ".join(args[:12]) + " ...\n" + p.stderr[-3000:] + "\n")
        raise SystemExit(f"ffmpeg failed ({p.returncode})")
    return p


def ass_time(t):
    t = max(t, 0)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def ass_escape(s):
    return s.replace("\n", r"\N")


def write_ass(subs, offset, path):
    """字幕ファイルを書き出す。上段が日本語、下段がポルトガル語。"""
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: JA,{FONT_NAME},54,&H00FFFFFF,&H00201A14,&HB0000000,1,0,1,4,2,2,120,120,150,1
Style: PT,{FONT_NAME},42,&H0060DCFF,&H00201A14,&HB0000000,1,0,1,4,2,2,120,120,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for start, end, ja, pt in subs:
        s, e = start - offset, end - offset
        if e <= 0:
            continue
        # ポルトガル語の行数ぶんだけ日本語を持ち上げ、重ならないようにする。
        pt_lines = pt.count("\n") + 1
        ja_margin = 60 + pt_lines * 52 + 34
        lines.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},JA,,0,0,{ja_margin},,"
                     f"{ass_escape(ja)}")
        lines.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},PT,,0,0,60,,"
                     f"{ass_escape(pt)}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(lines) + "\n")


def build_clip(item, src_dir, work, idx):
    src = os.path.join(src_dir, item["src"])
    start, end = item["start"], item["end"]
    dur = end - start
    ass = os.path.join(work, f"seg{idx:02d}.ass")
    write_ass(item["subs"], start, ass)

    if item.get("portrait"):
        # 縦動画は、ぼかした同じ映像を背景に敷いて 16:9 に収める。
        vf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,"
              f"crop={W}:{H},gblur=sigma=32,eq=brightness=-0.06[bg];"
              f"[0:v]scale=-2:{H}[fg];[bg][fg]overlay=(W-w)/2:0[v0]")
    else:
        vf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=decrease,"
              f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black[v0]")
    # 字幕は最後に焼き込む。setpts でクリップ先頭を 0 に揃える。
    vf += f";[v0]subtitles='{ass}':fontsdir=/usr/share/fonts[v]"

    af = "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"
    # モンタージュのように次々つなぐ素材は、頭と尻の音をなでてブツ切り音を消す。
    fade = item.get("afade")
    if fade:
        af += f",afade=t=in:st=0:d={fade},afade=t=out:st={dur - fade:.2f}:d={fade}"

    out = os.path.join(work, f"seg{idx:02d}.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start}", "-t", f"{dur}", "-i", src,
         "-filter_complex", vf, "-af", af,
         "-map", "[v]", "-map", "0:a:0", *VOPTS, *AOPTS, out])
    return out


def build_photo(item, src_dir, work, idx):
    """写真を1枚、ゆっくり寄りながら映す。運動会や長小祭りの記録写真用。"""
    src = os.path.join(src_dir, item["src"])
    dur = item["dur"]
    ass = os.path.join(work, f"seg{idx:02d}.ass")
    caption = [[0.3, dur - 0.3, item.get("ja", ""), item.get("pt", "")]] \
        if item.get("ja") or item.get("pt") else []
    write_ass(caption, 0, ass)

    # 写真は縦横比がまちまちなので、切り落とさずに収め、余白はぼかした同じ写真で埋める。
    zoom = item.get("zoom", 1.06)
    vf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
          f"gblur=sigma=40,eq=brightness=-0.08[bg];"
          f"[0:v]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
          f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[comp];"
          f"[comp]scale=w='{W}*(1+{zoom - 1:.4f}*t/{dur})':"
          f"h='{H}*(1+{zoom - 1:.4f}*t/{dur})':eval=frame,crop={W}:{H}[z];"
          f"[z]subtitles='{ass}':fontsdir=/usr/share/fonts[v]")

    out = os.path.join(work, f"seg{idx:02d}.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", f"{dur}", "-i", src,
         "-f", "lavfi", "-t", f"{dur}", "-i",
         "anullsrc=channel_layout=stereo:sample_rate=48000",
         "-filter_complex", vf, "-map", "[v]", "-map", "1:a", *VOPTS, *AOPTS, out])
    return out


def build_card(item, work, idx):
    png = os.path.join(work, f"card{idx:02d}.png")
    cards.render(item, png)
    dur = item["dur"]
    out = os.path.join(work, f"seg{idx:02d}.mp4")
    # 前後 0.4 秒のフェードでカット感をやわらげる。
    vf = (f"fps={FPS},format=yuv420p,"
          f"fade=t=in:st=0:d=0.4,fade=t=out:st={dur - 0.4:.2f}:d=0.4")
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", f"{dur}", "-i", png,
         "-f", "lavfi", "-t", f"{dur}", "-i",
         "anullsrc=channel_layout=stereo:sample_rate=48000",
         "-vf", vf, "-map", "0:v", "-map", "1:a", *VOPTS, *AOPTS, out])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--edl", default=os.path.join(os.path.dirname(__file__), "edl.json"))
    a = ap.parse_args()

    os.makedirs(a.work, exist_ok=True)
    edl = json.load(open(a.edl, encoding="utf-8"))

    segments = []
    for i, item in enumerate(edl["timeline"]):
        kind = item["type"]
        print(f"[{i + 1}/{len(edl['timeline'])}] {kind}: "
              f"{item.get('src') or item.get('ja', '')[:24]}", flush=True)
        builder = {"clip": lambda: build_clip(item, a.src, a.work, i),
                   "photo": lambda: build_photo(item, a.src, a.work, i),
                   "card": lambda: build_card(item, a.work, i)}[kind]
        segments.append(builder())

    lst = os.path.join(a.work, "concat.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for s in segments:
            f.write(f"file '{os.path.abspath(s)}'\n")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
         "-c", "copy", "-movflags", "+faststart", a.out])

    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", a.out], capture_output=True, text=True
                         ).stdout.strip()
    print(f"\n完成: {a.out}  ({float(dur):.1f} 秒)")


if __name__ == "__main__":
    main()
