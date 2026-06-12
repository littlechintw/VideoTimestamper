#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VideoTimestamper —  在影片每一個影格上烙印「真實拍攝時間」的小工具。

功能特色：
  * 互動式選擇輸入檔案（支援檔案總管 GUI，無 GUI 時自動退回文字輸入）
  * 自訂輸出檔名，預設為「原檔名 + _Timestamp」
  * 可調整時間格式、字體大小（預設依解析度自動縮放）、文字位置、顏色
  * 加上半透明底框讓時間在任何畫面都看得清楚
  * 自動偵測原影片是否有聲音，有才合併，避免報錯
  * 顯示處理進度與預估剩餘時間（ETA）
  * 全程以暫存檔處理，完成後才輸出最終檔案，並自動清除暫存

使用方式：
  python main.py                         # 全程互動式
  python main.py input.mov               # 指定輸入，其餘互動式
  python main.py input.mov -o out.mp4    # 指定輸入與輸出
  python main.py input.mov -s "2023/05/02 18:00:03" --position bottom-right
  python main.py -h                      # 查看所有參數
"""

import argparse
import datetime
import os
import subprocess
import sys

import cv2


# ----------------------------------------------------------------------------- #
#  小工具函式
# ----------------------------------------------------------------------------- #
def parse_color(value):
    """把 'R,G,B' 字串轉成 OpenCV 用的 (B, G, R) tuple。"""
    try:
        r, g, b = (int(x) for x in value.split(","))
        for c in (r, g, b):
            if not 0 <= c <= 255:
                raise ValueError
        return (b, g, r)  # OpenCV 使用 BGR
    except Exception:
        raise argparse.ArgumentTypeError(
            f"顏色格式錯誤：'{value}'，請使用 'R,G,B'（每個值 0~255），例如 255,255,255"
        )


def human_time(seconds):
    """把秒數轉成 m:ss 或 h:mm:ss 的可讀字串。"""
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def pick_file_gui():
    """嘗試用 GUI 檔案總管選檔；沒有 GUI 環境就回傳 None。"""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        path = filedialog.askopenfilename(
            title="選擇要加上時間戳的影片",
            filetypes=[
                ("影片檔", "*.mov *.mp4 *.avi *.mkv *.m4v *.flv *.wmv"),
                ("所有檔案", "*.*"),
            ],
        )
        root.destroy()
        return path or None
    except Exception:
        return None


def resolve_input_path(cli_path):
    """決定輸入檔案：命令列參數 > GUI 選檔 > 文字輸入。"""
    if cli_path:
        return cli_path

    gui_path = pick_file_gui()
    if gui_path:
        return gui_path

    while True:
        path = input("請輸入影片檔案路徑\n> ").strip().strip('"').strip("'")
        if path:
            return path
        print("路徑不可為空，請重新輸入。")


def resolve_output_path(cli_output, input_path, suffix, interactive):
    """決定輸出檔名：命令列參數 > 互動輸入 > 預設（原檔名 + 後綴）。"""
    stem, _ = os.path.splitext(os.path.basename(input_path))
    default_name = os.path.join(
        os.path.dirname(os.path.abspath(input_path)), f"{stem}{suffix}.mp4"
    )

    if cli_output:
        return cli_output

    if interactive:
        prompt = (
            f"請輸入輸出檔名（直接按 Enter 使用預設：{os.path.basename(default_name)}）\n> "
        )
        name = input(prompt).strip().strip('"').strip("'")
        if name:
            if not os.path.splitext(name)[1]:
                name += ".mp4"
            return name

    return default_name


def resolve_start_time(cli_start, input_path):
    """決定起始時間：命令列參數 > 互動輸入（預設帶入檔案修改時間）。"""
    fmt = "%Y/%m/%d %H:%M:%S"

    if cli_start:
        return datetime.datetime.strptime(cli_start, fmt)

    # 以影片檔案的修改時間當作預設起始時間，通常等於拍攝/錄影時間
    try:
        default_dt = datetime.datetime.fromtimestamp(os.path.getmtime(input_path))
    except OSError:
        default_dt = datetime.datetime.now()
    default_str = default_dt.strftime(fmt)

    while True:
        raw = input(
            f"請輸入影片的起始時間（格式 {fmt}）\n"
            f"直接按 Enter 使用檔案時間：{default_str}\n> "
        ).strip()
        if not raw:
            return default_dt
        try:
            return datetime.datetime.strptime(raw, fmt)
        except ValueError:
            print(f"時間格式錯誤，請使用 {fmt}，例如 2023/05/02 18:00:03")


def has_audio_stream(path):
    """用 ffprobe 偵測影片是否含有音訊軌。"""
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-select_streams", "a",
                "-show_entries", "stream=codec_type",
                "-of", "csv=p=0",
                path,
            ],
            capture_output=True, text=True,
        )
        return "audio" in result.stdout
    except FileNotFoundError:
        return False


def ffmpeg_available():
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True)
        return True
    except FileNotFoundError:
        return False


def compute_text_origin(position, width, height, text_w, text_h, margin):
    """依位置代號計算文字左下角座標（OpenCV putText 的基準點）。"""
    positions = {
        "top-left": (margin, margin + text_h),
        "top-right": (width - text_w - margin, margin + text_h),
        "bottom-left": (margin, height - margin),
        "bottom-right": (width - text_w - margin, height - margin),
        "center": ((width - text_w) // 2, (height + text_h) // 2),
    }
    return positions[position]


# ----------------------------------------------------------------------------- #
#  主流程
# ----------------------------------------------------------------------------- #
def parse_args():
    parser = argparse.ArgumentParser(
        description="在影片每個影格上加上真實時間戳，並保留原始聲音。",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("input", nargs="?", help="輸入影片路徑（省略則會跳出選檔視窗或要求輸入）")
    parser.add_argument("-o", "--output", help="輸出影片路徑（預設：原檔名_Timestamp.mp4）")
    parser.add_argument("-s", "--start", help="起始時間，格式 'YYYY/MM/DD HH:MM:SS'")
    parser.add_argument("--suffix", default="_Timestamp", help="預設輸出檔名使用的後綴")
    parser.add_argument(
        "-f", "--format", default="%Y/%m/%d %H:%M:%S",
        help="時間顯示格式（Python strftime 語法）",
    )
    parser.add_argument(
        "-p", "--position", default="bottom-right",
        choices=["top-left", "top-right", "bottom-left", "bottom-right", "center"],
        help="時間戳顯示位置",
    )
    parser.add_argument(
        "--font-scale", type=float, default=0,
        help="字體大小；0 代表依影片解析度自動縮放",
    )
    parser.add_argument("--color", type=parse_color, default="255,255,255", help="文字顏色 R,G,B")
    parser.add_argument("--margin", type=int, default=30, help="文字距離邊緣的像素")
    parser.add_argument("--no-box", action="store_true", help="不要加半透明底框")
    parser.add_argument("--no-audio", action="store_true", help="不要合併原始聲音")
    parser.add_argument("-y", "--yes", action="store_true", help="輸出檔已存在時直接覆蓋，不詢問")
    return parser.parse_args()


def main():
    args = parse_args()

    # 1. 決定輸入 / 輸出 / 起始時間
    input_path = resolve_input_path(args.input)
    if not os.path.isfile(input_path):
        print(f"❌ 找不到輸入檔案：{input_path}")
        return 1

    interactive = args.output is None
    output_path = resolve_output_path(args.output, input_path, args.suffix, interactive)
    start_time = resolve_start_time(args.start, input_path)

    if os.path.abspath(output_path) == os.path.abspath(input_path):
        print("❌ 輸出檔名不能和輸入檔名相同。")
        return 1

    if os.path.exists(output_path) and not args.yes:
        ans = input(f"⚠️  '{output_path}' 已存在，要覆蓋嗎？[y/N] ").strip().lower()
        if ans not in ("y", "yes"):
            print("已取消。")
            return 1

    # 2. 開啟影片
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        print(f"❌ 無法開啟影片：{input_path}")
        return 1

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = args.font_scale if args.font_scale > 0 else max(0.6, height / 720.0)
    thickness = max(1, round(font_scale * 2))

    print(
        f"\n🎬 影片資訊：{width}x{height} @ {fps:.2f}fps，共 {total_frames} 影格"
        f"（約 {human_time(total_frames / fps)}）"
    )
    print(f"🕒 起始時間：{start_time.strftime('%Y/%m/%d %H:%M:%S')}")
    print(f"📍 時間戳位置：{args.position}，字體大小：{font_scale:.2f}")

    # 3. 以暫存檔輸出（先做純影像，稍後再合併聲音）
    base, _ = os.path.splitext(output_path)
    temp_video = f"{base}.__timestamp_tmp__.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(temp_video, fourcc, fps, (width, height))
    if not out.isOpened():
        print("❌ 無法建立輸出影片，請確認路徑可寫入。")
        cap.release()
        return 1

    # 4. 逐格處理
    frame_count = 0
    start_clock = datetime.datetime.now()
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            current_time = start_time + datetime.timedelta(seconds=frame_count / fps)
            time_str = current_time.strftime(args.format)

            (text_w, text_h), baseline = cv2.getTextSize(time_str, font, font_scale, thickness)
            x, y = compute_text_origin(args.position, width, height, text_w, text_h, args.margin)

            if not args.no_box:
                pad = 8
                overlay = frame.copy()
                cv2.rectangle(
                    overlay,
                    (x - pad, y - text_h - pad),
                    (x + text_w + pad, y + baseline + pad),
                    (0, 0, 0),
                    cv2.FILLED,
                )
                cv2.addWeighted(overlay, 0.45, frame, 0.55, 0, frame)

            cv2.putText(frame, time_str, (x, y), font, font_scale, args.color, thickness, cv2.LINE_AA)
            out.write(frame)

            frame_count += 1
            if total_frames > 0 and frame_count % 50 == 0:
                progress = frame_count / total_frames
                elapsed = (datetime.datetime.now() - start_clock).total_seconds()
                eta = elapsed / progress * (1 - progress) if progress > 0 else 0
                bar_len = 30
                filled = int(bar_len * progress)
                bar = "█" * filled + "░" * (bar_len - filled)
                sys.stdout.write(
                    f"\r處理中 |{bar}| {progress*100:5.1f}%  "
                    f"{frame_count}/{total_frames}  ETA {human_time(eta)}"
                )
                sys.stdout.flush()
    except KeyboardInterrupt:
        print("\n⚠️  使用者中斷，正在清理...")
        cap.release()
        out.release()
        if os.path.exists(temp_video):
            os.remove(temp_video)
        return 130
    finally:
        cap.release()
        out.release()

    sys.stdout.write("\r" + " " * 80 + "\r")
    print("✅ 影像處理完成。")

    # 5. 合併聲音（若有）
    merge_audio = not args.no_audio and ffmpeg_available() and has_audio_stream(input_path)
    if merge_audio:
        print("🔊 正在合併原始聲音...")
        result = subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", temp_video,
                "-i", input_path,
                "-c:v", "copy",
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-shortest",
                output_path,
            ],
            capture_output=True, text=True,
        )
        if result.returncode == 0:
            os.remove(temp_video)
        else:
            print("⚠️  合併聲音失敗，輸出無聲音版本。ffmpeg 訊息：")
            print(result.stderr.strip()[-500:])
            os.replace(temp_video, output_path)
    else:
        if not args.no_audio and not has_audio_stream(input_path):
            print("ℹ️  原影片沒有聲音軌，輸出無聲音版本。")
        os.replace(temp_video, output_path)

    print(f"\n🎉 完成！輸出檔案：{output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
