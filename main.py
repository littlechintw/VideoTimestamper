import cv2
import datetime
import subprocess
import os

# Get the argv
if len(os.sys.argv) > 1:
    video_path = os.sys.argv[1]
else:
    video_path = 'Untitled.mov'

# 設定影片檔案路徑、開始時間
output_path = 'output.mp4'
# Get now time with format %Y/%m/%d %H:%M:%S'
nowTime = datetime.datetime.now().strftime('%Y/%m/%d %H:%M:%S')
start_time_str = input("Starting time (" + nowTime + ") \n> ")# '2023/05/02 18:00:03'
start_time = datetime.datetime.strptime(start_time_str, '%Y/%m/%d %H:%M:%S')

# 讀取影片檔案
cap = cv2.VideoCapture(video_path)

# 取得影片的寬度和高度
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

# 取得影片的 FPS
fps = cap.get(cv2.CAP_PROP_FPS)

# 取得影片的總影格數
total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

# 設定文字的字型和大小
font = cv2.FONT_HERSHEY_SIMPLEX
font_scale = 1

# 設定編解碼器
fourcc = cv2.VideoWriter_fourcc(*'mp4v')

# 創建一個名為 output.mp4 的影片檔案
out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

# 初始化已處理的影格數
frame_count = 0

# 處理影片中的每一個影格
while True:
    # 讀取影格
    ret, frame = cap.read()
    if not ret:
        break
    
    # 計算當前時間
    current_time = start_time + datetime.timedelta(seconds=frame_count/fps)

    # 將時間轉換為字串
    time_str = current_time.strftime('%Y/%m/%d %H:%M:%S')

    # 在影格上加上時間標籤
    cv2.putText(frame, time_str, (width-400, height-30), font, font_scale, (255, 255, 255), 2, cv2.LINE_AA)

    # 將影格寫入影片檔案
    out.write(frame)

    # 計算當前進度
    if (frame_count % 100) == 0:
        progress = (frame_count / total_frames) * 100
        print('Progress: {:.2f}%'.format(progress))

    # 等待按下 'q' 鍵結束程式
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

    # 更新已處理的影格數
    frame_count += 1

# 釋放資源並關閉視窗
cap.release()
out.release()

print('Vedio Done!')
print('Adding voice...')

subprocess.call(['ffmpeg', '-i', 'output.mp4', '-i', video_path, '-c:v', 'copy', '-map', '0:v:0', '-map', '1:a:0', '-shortest', 'output_voice.mp4'])

print('Done!')
