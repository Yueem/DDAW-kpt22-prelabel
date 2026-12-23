# 22 點預標註

在電腦上用 MediaPipe Face Landmarker 批次產生 MOIS 的 22 點 YOLO Pose 標註與索引疊圖。另附灰階色調轉換工具，供 RGB 與模擬 IR 色調的同圖比較。

## Windows 環境

先安裝 **64 位元 Python 3.10–3.14**。本工具以 Windows x64、Python 3.14 和 MediaPipe 0.10.35 驗證。從 repo 根目錄開啟 PowerShell，執行以下指令。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

設定腳本會建立 `.venv`、安裝 `requirements.txt`、下載 Google 的 `models/face_landmarker.task` 並核對 SHA-256。第一次設定需要網路，安裝後直接呼叫虛擬環境內的 Python。若有多套 Python，可加上 `-Python "C:\path\to\python.exe"` 選擇。

## Docker 容器內配置

下列指令在已進入的 **Debian Linux x86-64 容器**內執行。範例使用 Python 3.12，與專案的 Dockerfile 相同。先進入容器中的 repo 目錄。第一組安裝系統套件的指令需要 root 權限。

```bash
apt-get update
apt-get install -y --no-install-recommends fonts-dejavu-core libgl1 libglib2.0-0 libportaudio2
```

在 repo 目錄設定 Python 環境，下載權重並驗證。以下指令假設容器已有 Python 及 venv，例如 `python:3.12-slim-bookworm`。

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements.txt
python -m pip check

mkdir -p models
python -c "from urllib.request import urlretrieve; urlretrieve('https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task', 'models/face_landmarker.task')"
echo '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff  models/face_landmarker.task' | sha256sum -c -
```

## Python 功能指令

以下以 Linux 容器內的路徑為例。`/data/images` 是輸入，`/output` 是可寫入的輸出位置。Windows 可將指令開頭的 `python` 換成 `.\.venv\Scripts\python.exe`，並使用 Windows 路徑。

| 功能 | 容器內指令 |
|---|---|
| 查看預標註選項 | `python prelabel_kpt22.py --help` |
| 處理單張圖片 | `python prelabel_kpt22.py --input /data/images/example.jpg --output /output/one_face` |
| 遞迴處理整個資料夾 | `python prelabel_kpt22.py --input /data/images --output /output/review_rgb` |
| 先處理按路徑排序的前 20 張 | `python prelabel_kpt22.py --input /data/images --output /output/preview --limit 20` |
| 每張圖最多處理兩張人臉 | `python prelabel_kpt22.py --input /data/images --output /output/multi_face --max-faces 2` |
| 指定另一個相容的權重檔 | `python prelabel_kpt22.py --input /data/images --output /output/custom --model /data/face_landmarker.task` |
| 先轉成模擬 IR 灰階再預標註 | `python prelabel_kpt22.py --input /data/images --output /output/review_ir --ir` |
| 查看灰階轉換選項 | `python prepare_ir_tone.py --help` |
| 單獨轉成灰階 PNG，可調色調參數 | `python prepare_ir_tone.py /data/images /output/ir_images --gamma 0.9 --contrast 1.10` |

每次預標註都會輸出 JPG、YOLO Pose TXT 與帶索引的 PNG 疊圖。重跑時請使用新的輸出子目錄。

## 批次產生標註與疊圖

```powershell
.\.venv\Scripts\python.exe .\prelabel_kpt22.py --input "C:\data\images" --output .\review_rgb --limit 20
```

輸入可為單張影像或資料夾。資料夾會遞迴處理，支援 JPG、PNG、BMP、WebP 和 TIFF。預設每張最多處理一張臉。移除 `--limit` 可跑整批，可用 `--max-faces 2` 調整每張臉數，或用 `--model` 指定另一個相容的 Face Landmarker 模型。輸出請指定輸入樹以外的新資料夾或空目錄。

| 輸出 | 內容 |
|---|---|
| `images/` | 偵測所用的 JPG，保留輸入尺寸與相對子目錄 |
| `labels/` | 與 JPG 同名、同相對路徑的 YOLO Pose TXT，每張臉一行 |
| `overlays/` | 帶索引、臉框、雙眼局部放大圖的 PNG |

每行共 **71 欄**，依序為 `0 cx cy w h` 加上 22 組 `x y v`。位置與框尺寸依整張影像正規化。人臉框取自面部網格範圍。缺失點留在原槽並填 `0 0 0`。沒偵測到臉時，會保留 JPG、空白 TXT 和提示疊圖。請先複核這些影像再納入訓練。先將需要 EXIF 轉正的影像轉為訓練時使用的方向，再批次匯出。

若合併既有資料集，只需把本工具產生的 class 0 人臉列納入標註，保留現有閉眼、抽菸等類別列。YOLO Pose YAML 的 `kpt_shape` 維持 `[22, 3]`。

## 點位與瞳孔檢查

下表以正面時的**畫面座標左右**為準。人物轉頭後仍使用同一索引。

| MOIS KPT | 意義 | MediaPipe 索引 |
|---|---|---|
| 0–4 | 畫面左側上眼皮、下眼皮、外角、內角、虹膜中心 | 159、145、33、133、468 |
| 5–9 | 畫面右側上眼皮、下眼皮、內角、外角、虹膜中心 | 386、374、362、263、473 |
| 10–12 | 鼻尖、畫面左嘴角、畫面右嘴角 | 1、61、291 |
| 13 | 畫面左嘴角旁上唇 | 185 |
| 14 | 畫面右嘴角旁上唇 | 409 |
| 15 | 畫面左嘴角旁下唇 | 146 |
| 16 | 畫面右嘴角旁下唇 | 375 |
| 17 | 下巴 | 152 |
| 18 | 畫面左側上耳附近的臉側輪廓 | 127 |
| 19 | 畫面左側下耳附近的臉側輪廓 | 132 |
| 20 | 畫面右側上耳附近的臉側輪廓 | 356 |
| 21 | 畫面右側下耳附近的臉側輪廓 | 361 |

KPT13～16 採用靠近兩邊嘴角的外唇點。KPT18～21 是固定的臉側輪廓近似點，對照原本耳點的順序。若下游使用這四點做 PnP，對應的 3D 點也應採用相同的臉側位置。

眼睛放大區的洋紅點是 **KPT4／KPT9**，綠色十字是眼角中點。X／Y 顯示瞳孔相對眼角中點的局部偏移，單位是眼寬。可固定頭部、只移動眼球，再比較數值和疊圖。虹膜中心作為瞳孔預標註，訓練前應複核遮擋、閉眼、眼鏡反光與唇部定義。

## 模擬 IR 色調

```powershell
.\.venv\Scripts\python.exe .\prelabel_kpt22.py --input "C:\data\images" --output .\review_ir --ir
```

`--ir` 用 gamma 0.9、contrast 1.10 轉換灰階，儲存灰階 JPG，再用該張 JPG 執行偵測。轉換保留像素尺寸、方向與子目錄。若要獨立產出 PNG 或調整 gamma、contrast，可執行上表的 `prepare_ir_tone.py` 指令。紅外光下的鏡片反光、亮暗瞳孔及感測器噪聲需以原生 IR 影格驗證。

## 資料來源

- [Google MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) 提供預訓練權重，安裝腳本會下載固定版本。
- [MPIIFaceGaze](https://doi.org/10.18419/DARUS-3240) 曾用於本機試跑，限非商業科學用途。資料、衍生影像及標註應依各自的授權保存。
- [Ultralytics YOLO Pose 標註格式](https://docs.ultralytics.com/datasets/pose/) 可對照欄位與資料集配置。

本 repo 僅收錄工具程式碼、設定腳本及說明。資料集、輸入影像、模型權重與測試輸出另外保存。
