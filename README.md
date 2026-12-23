# MOIS 22 點預標註

在電腦上用 MediaPipe Face Landmarker 批次產生 MOIS 的 22 點 YOLO Pose 標註與索引疊圖。另附灰階色調轉換工具，供 RGB 與模擬 IR 色調的同圖比較。

## Windows 環境

先安裝 **64 位元 Python 3.10–3.14**。本工具以 Windows x64、Python 3.14 和 MediaPipe 0.10.35 驗證。從 repo 根目錄開啟 PowerShell，執行以下指令。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

設定腳本會建立 `.venv`、安裝 `requirements.txt`、下載 Google 的 `models/face_landmarker.task` 並核對 SHA-256。第一次設定需要網路，安裝後直接呼叫虛擬環境內的 Python。若有多套 Python，可加上 `-Python "C:\path\to\python.exe"` 選擇。

## Docker 環境

在 Windows 啟動 Docker Desktop 並使用 Linux 容器。從 repo 根目錄執行下列 PowerShell 指令。容器為 CPU 環境，使用 Linux x86-64 的 MediaPipe 套件。在建置時安裝套件、下載並校驗模型，再載入模型測試一次。執行時可關閉網路。

```powershell
docker build --platform linux/amd64 -t mois-kpt22:local .
docker run --rm --platform linux/amd64 --network none mois-kpt22:local
```

第二行會顯示預標註工具的說明。把下列輸入目錄換成你的圖片所在位置。輸入掛載為唯讀，TXT 與疊圖會寫回主機的 `docker_output\review_rgb`。

```powershell
$images = (Resolve-Path 'C:\data\images').Path
$output = New-Item -ItemType Directory -Force -Path .\docker_output
$outputPath = $output.FullName

docker run --rm --platform linux/amd64 --network none `
  --mount "type=bind,source=$images,target=/input,readonly" `
  --mount "type=bind,source=$outputPath,target=/output" `
  mois-kpt22:local prelabel_kpt22.py /input /output/review_rgb --limit 20
```

要測試模擬 IR 色調，可用同一個環境先轉成灰階，再對轉換圖預標註。

```powershell
docker run --rm --platform linux/amd64 --network none `
  --mount "type=bind,source=$images,target=/input,readonly" `
  --mount "type=bind,source=$outputPath,target=/output" `
  mois-kpt22:local prepare_ir_tone.py /input /output/ir_images

docker run --rm --platform linux/amd64 --network none `
  --mount "type=bind,source=$outputPath,target=/output" `
  mois-kpt22:local prelabel_kpt22.py /output/ir_images /output/review_ir
```

重跑時請換新的輸出子目錄。Docker 的建置內容只包含程式碼及相依清單，影像在執行時由本機掛載。

## 批次產生標註與疊圖

```powershell
.\.venv\Scripts\python.exe .\prelabel_kpt22.py "C:\data\images" .\review_rgb --limit 20
```

輸入可為單張影像或資料夾。資料夾會遞迴處理，支援 JPG、PNG、BMP、WebP 和 TIFF。預設每張最多處理一張臉。移除 `--limit` 可跑整批，可用 `--max-faces 2` 調整每張臉數，或用 `--model` 指定另一個相容的 Face Landmarker 模型。輸出請指定輸入樹以外的新資料夾或空目錄。

| 輸出 | 內容 |
|---|---|
| `labels/` | 每張圖同名 YOLO Pose TXT，每張臉一行 |
| `overlays/` | 帶索引、臉框、雙眼局部放大圖的 PNG |

每行共 **71 欄**，依序為 `0 cx cy w h` 加上 22 組 `x y v`。位置與框尺寸依整張輸入影像正規化。人臉框取自面部網格範圍。缺失點留在原槽並填 `0 0 0`。沒偵測到臉的影像會留下提示疊圖，供人工複核。先將需要 EXIF 轉正的影像轉為訓練時使用的方向，再批次匯出。

若合併既有資料集，只需把本工具產生的 class 0 人臉列納入標註，保留現有閉眼、抽菸等類別列。YOLO Pose YAML 的 `kpt_shape` 維持 `[22, 3]`。

## 點位與瞳孔檢查

下表以正面時的**畫面座標左右**為準。人物轉頭後仍使用同一索引。

| MOIS KPT | 意義 | MediaPipe 索引 |
|---|---|---|
| 0–4 | 畫面左側上眼皮、下眼皮、外角、內角、虹膜中心 | 159、145、33、133、468 |
| 5–9 | 畫面右側上眼皮、下眼皮、內角、外角、虹膜中心 | 386、374、362、263、473 |
| 10–12 | 鼻尖、畫面左嘴角、畫面右嘴角 | 1、61、291 |
| 13–16 | 畫面左／右上唇、畫面左／右下唇 | 82、312、87、317 |
| 17 | 下巴 | 152 |
| 18–21 | 四個耳點 | 保留缺失值，可人工補標 |

眼睛放大區的洋紅點是 **KPT4／KPT9**，綠色十字是眼角中點。X／Y 顯示瞳孔相對眼角中點的局部偏移，單位是眼寬。可固定頭部、只移動眼球，再比較數值和疊圖。虹膜中心作為瞳孔預標註，訓練前應複核遮擋、閉眼、眼鏡反光與唇部定義。

## 模擬 IR 色調

```powershell
.\.venv\Scripts\python.exe .\prepare_ir_tone.py "C:\data\images" .\ir_images --gamma 0.9 --contrast 1.10
.\.venv\Scripts\python.exe .\prelabel_kpt22.py .\ir_images .\review_ir
```

轉換保留像素尺寸、方向與子目錄，以灰階 PNG 儲存。小於 1 的 gamma 提亮中間調，contrast 調整中灰附近的對比。此流程適合比較灰階外觀的影響。紅外光下鏡片反光、亮暗瞳孔及感測器噪聲需以原生 IR 影格驗證。

## 資料來源

- [Google MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) 提供預訓練權重，安裝腳本會下載固定版本。
- [MPIIFaceGaze](https://doi.org/10.18419/DARUS-3240) 曾用於本機試跑，限非商業科學用途。資料、衍生影像及標註應依各自的授權保存。
- [Ultralytics YOLO Pose 標註格式](https://docs.ultralytics.com/datasets/pose/) 可對照欄位與資料集配置。

本 repo 僅收錄工具程式碼、設定腳本及說明。資料集、輸入影像、模型權重與測試輸出另外保存。
