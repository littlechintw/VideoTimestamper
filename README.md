# VideoTimestamper 影片時間戳工具

在影片的**每一個影格**上烙印「真實拍攝時間」，並完整保留原始聲音。
適合監控側錄、實驗記錄、行車記錄、縮時攝影等需要在畫面上標註絕對時間的情境。

只要給定一個「起始時間」，程式會依照影片的 FPS 自動為每一格往後遞增時間，
讓畫面上的時鐘和真實世界同步前進。

---

## ✨ 功能特色

- 🗂️ **互動式選檔**：不帶參數執行時會跳出檔案總管選檔視窗；若環境沒有 GUI，會自動退回文字輸入。
- 📝 **自訂輸出檔名**：預設輸出為「原檔名 + `_Timestamp`」，也可以在執行時自行輸入或用參數指定。
- 🎨 **高度可調整**：時間格式、字體大小、文字位置、顏色、邊距都能自訂。
- 🔆 **自動縮放字體**：預設依影片解析度自動調整字體大小，4K 或 480p 都清楚。
- 🟦 **半透明底框**：時間文字加上底框，在亮色或雜亂畫面上一樣看得清楚。
- 🔊 **智慧處理聲音**：自動偵測原影片是否有聲音，有才合併，沒有也不會報錯。
- 📊 **進度條與 ETA**：處理過程顯示進度條與預估剩餘時間。
- 🧹 **安全輸出**：全程使用暫存檔，完成後才產生最終檔案並自動清理暫存；輸出檔已存在時會先詢問。

---

## 📦 安裝需求

### 1. Python 套件

```bash
pip install -r requirements.txt
```

（只需要 `opencv-python`。）

### 2. FFmpeg（合併聲音用）

合併原始聲音需要系統已安裝 [FFmpeg](https://ffmpeg.org/)。

```bash
# macOS
brew install ffmpeg

# Ubuntu / Debian
sudo apt install ffmpeg

# Windows（使用 winget）
winget install Gyan.FFmpeg
```

> 沒有安裝 FFmpeg 也能執行，只是不會合併聲音，輸出為無聲版本。

---

## 🚀 使用方式

### 最簡單：全程互動式

```bash
python main.py
```

會依序引導你：選擇影片 → 輸入輸出檔名 → 輸入起始時間。

### 指定輸入檔案

```bash
python main.py input.mov
```

### 指定輸入與輸出

```bash
python main.py input.mov -o result.mp4
```

### 進階範例

```bash
# 指定起始時間，時間戳放右下角
python main.py input.mov -s "2023/05/02 18:00:03" --position bottom-right

# 只顯示時:分:秒，黃色文字，放左上角
python main.py input.mov -f "%H:%M:%S" --color 255,255,0 --position top-left

# 不要底框、不要合併聲音、覆蓋已存在的輸出檔
python main.py input.mov --no-box --no-audio -y
```

---

## ⚙️ 參數說明

| 參數 | 說明 | 預設值 |
|------|------|--------|
| `input` | 輸入影片路徑（省略則跳出選檔視窗或要求輸入） | 互動式 |
| `-o, --output` | 輸出影片路徑 | `原檔名_Timestamp.mp4` |
| `-s, --start` | 起始時間，格式 `YYYY/MM/DD HH:MM:SS` | 互動式（預設帶入檔案修改時間） |
| `--suffix` | 預設輸出檔名使用的後綴 | `_Timestamp` |
| `-f, --format` | 時間顯示格式（Python `strftime` 語法） | `%Y/%m/%d %H:%M:%S` |
| `-p, --position` | 時間戳位置：`top-left` / `top-right` / `bottom-left` / `bottom-right` / `center` | `bottom-right` |
| `--font-scale` | 字體大小；`0` 代表依解析度自動縮放 | `0`（自動） |
| `--color` | 文字顏色，格式 `R,G,B`（0~255） | `255,255,255`（白） |
| `--margin` | 文字距離邊緣的像素 | `30` |
| `--no-box` | 不要加半透明底框 | 關閉 |
| `--no-audio` | 不要合併原始聲音 | 關閉 |
| `-y, --yes` | 輸出檔已存在時直接覆蓋，不詢問 | 關閉 |

查看完整說明：

```bash
python main.py -h
```

---

## 💡 時間格式參考

`-f / --format` 使用 Python 的 [`strftime`](https://docs.python.org/3/library/datetime.html#strftime-and-strptime-format-codes) 語法：

| 範例 | 輸出 |
|------|------|
| `%Y/%m/%d %H:%M:%S` | `2023/05/02 18:00:03` |
| `%H:%M:%S` | `18:00:03` |
| `%Y-%m-%d %H:%M` | `2023-05-02 18:00` |
| `%m/%d %H:%M:%S` | `05/02 18:00:03` |

> 注意：起始時間（`-s`）的輸入格式固定為 `YYYY/MM/DD HH:MM:SS`，
> 而 `-f` 控制的是「畫面上顯示」的格式，兩者可以不同。

---

## 🔧 運作原理

1. 用 OpenCV 逐格讀取影片。
2. 依 `當前時間 = 起始時間 + (影格編號 / FPS)` 算出每一格對應的真實時間。
3. 把時間字串（含半透明底框）畫到該影格上，寫入暫存影片。
4. 用 FFmpeg 把原影片的聲音軌複製合併回去（`-c:v copy` 不重新編碼，速度快、畫質不損）。
5. 完成後把暫存檔換名為最終輸出檔。

---

## ❓ 常見問題

**Q：執行時沒有跳出選檔視窗？**
A：代表你的 Python 沒有 `tkinter`（GUI 模組）。程式會自動退回文字輸入，直接貼上路徑即可，或用參數 `python main.py 路徑` 指定。

**Q：輸出影片沒有聲音？**
A：可能是原影片本來就沒有聲音、未安裝 FFmpeg，或加了 `--no-audio`。程式會在訊息中說明原因。

**Q：時間戳被畫面切到 / 太大或太小？**
A：用 `--font-scale` 手動指定字體大小，或用 `--margin` 調整邊距、`--position` 換位置。

**Q：可以處理 `.mkv` / `.avi` 等格式嗎？**
A：可以，只要 OpenCV 與 FFmpeg 支援即可；輸出固定為 `.mp4`。

---

## 📄 授權

MIT License
