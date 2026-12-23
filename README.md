# 22 點預標註

在電腦上用 MediaPipe Face Landmarker 批次產生 ADDW/DDAW 的 22 點 YOLO Pose 標註與索引疊圖。另附灰階色調轉換工具，供 RGB 與模擬 IR 色調的同圖比較。

## 在 Linux Docker 容器內安裝

以下指令都在已進入的 **Debian Linux x86-64** 容器內執行，以 `python:3.12-slim-bookworm` 為例。首次安裝需要網路。

### 1. 安裝 Git 與系統套件

在容器內以 root 身分執行。

```bash
apt-get update
apt-get install -y --no-install-recommends ca-certificates git fonts-dejavu-core libgl1 libglib2.0-0 libportaudio2
```

### 2. 從 GitHub 下載專案

在容器內可寫入的目錄執行。

```bash
git clone https://github.com/Yueem/mois-kpt22-prelabel.git
cd mois-kpt22-prelabel
```

這是私人儲存庫。若 Git 要求登入，輸入有存取權限的 GitHub 帳號，並在密碼提示處輸入可讀取此儲存庫的 Personal Access Token。[GitHub HTTPS 認證說明](https://docs.github.com/en/get-started/git-basics/about-remote-repositories#cloning-with-https-urls)

### 3. 依 requirements.txt 安裝 Python 套件

在專案目錄建立並啟用 Python 3.12 虛擬環境，再用專案內的 `requirements.txt` 安裝 MediaPipe、Pillow 與 NumPy。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements.txt
python -m pip check
```

### 4. 下載 MediaPipe 模型

```bash
mkdir -p models
python -c "from urllib.request import urlretrieve; urlretrieve('https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task', 'models/face_landmarker.task')"
echo '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff  models/face_landmarker.task' | sha256sum -c -
```

## Python 功能指令

以下使用 Linux Bash，請先啟用上方的虛擬環境。`/data/images` 是輸入，`/output` 是可寫入的輸出位置。

| 功能 | Linux 指令 |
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
| 將疊圖每四張排成 2×2 拼圖 | `python make_collages.py --input /output/review_ir/overlays --output /output/collages_2x2` |

每次預標註都會輸出 JPG、YOLO Pose TXT 與帶索引的 PNG 疊圖。重跑時請使用新的輸出子目錄。

## 批次產生標註與疊圖

```bash
python prelabel_kpt22.py --input /data/images --output /output/review_rgb --limit 20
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

| ADDW/DDAW KPT | 意義 | MediaPipe 索引 |
|---|---|---|
| 0–4 | 畫面左側上眼皮、下眼皮、外角、內角、虹膜中心 | 159、145、33、133、468 |
| 5–9 | 畫面右側上眼皮、下眼皮、內角、外角、虹膜中心 | 386、374、362、263、473 |
| 10 | 鼻子（鼻尖區） | 4 |
| 11 | 上唇外輪廓靠中央，畫面左側 | 37 |
| 12 | 上唇外輪廓靠中央，畫面右側 | 267 |
| 13 | 下唇外輪廓靠中央，畫面左側 | 84 |
| 14 | 下唇外輪廓靠中央，畫面右側 | 314 |
| 15 | 畫面左嘴角旁下唇 | 146 |
| 16 | 畫面右嘴角旁下唇 | 375 |
| 17 | 下巴 | 152 |
| 18 | 畫面左側上耳附近的臉側輪廓 | 127 |
| 19 | 畫面左側下耳附近的臉側輪廓 | 132 |
| 20 | 畫面右側上耳附近的臉側輪廓 | 356 |
| 21 | 畫面右側下耳附近的臉側輪廓 | 361 |

KPT11～14 依紅點參考圖排列為上左、上右、下左、下右。KPT15～16 是靠近兩邊嘴角的下唇外輪廓。KPT18～21 是固定的臉側輪廓近似點，對照原本耳點的順序。

現有韌體的六點 PnP 將 KPT11／12 配對到 3D 嘴角。如果用新版標註訓練後部署，需先核對 PnP 的 2D／3D 配對。MediaPipe 原生嘴角為 `61／291`。

眼睛放大區的洋紅點是 **KPT4／KPT9**。綠色十字是同一隻眼睛的內外眼角與上下眼皮四點的算術平均，畫面左眼取 KPT0～3，畫面右眼取 KPT5～8。X／Y 顯示虹膜中心相對這個四點中心的局部偏移，單位是內外眼角之間的眼寬。可固定頭部、只移動眼球，再比較數值和疊圖。虹膜中心作為瞳孔預標註，訓練前應複核遮擋、閉眼、眼鏡反光與唇部定義。

## 2×2 拼圖與實測效果

先產出預標註疊圖，再執行拼圖腳本。預設依相對路徑排序，每四張產生一張 PNG，保留原始疊圖尺寸、KPT 編號、兩眼放大區和 X／Y 數字。末組不足四張時保留空格。

```bash
python prelabel_kpt22.py --input /data/images --output /output/review_ir --ir
python make_collages.py --input /output/review_ir/overlays --output /output/collages_2x2
```

有分組資料時，可使用 `--manifest`。CSV 的必要欄位為 `image,subject,selection`，`image` 是相對路徑，腳本會將副檔名換成 `.png` 去找疊圖。每位受測者各提供 `min_screen_x`、`max_screen_x`、`min_screen_y`、`max_screen_y` 一張，拼圖依序放在左上、右上、左下、右下。

```bash
python make_collages.py --input /output/review_ir/overlays \
  --output /output/collages_by_subject --manifest /data/sample_selection.csv
```

用 6 位受測者的 24 張 MPIIFaceGaze 照片在模擬 IR 模式重跑，24 張均輸出完整的 22 點，並產生 6 張 **2450×1856** 拼圖。與兩眼角中點相比，四點中心在 48 隻眼的原圖座標上偏移 **1.18～3.60 px**。綠色十字與 X／Y 參考位置跟著改變，24 份 YOLO TXT 與前版逐檔相同。這組數值描述兩種中心算法的差異。

## 模擬 IR 色調

```bash
python prelabel_kpt22.py --input /data/images --output /output/review_ir --ir
```

`--ir` 用 gamma 0.9、contrast 1.10 轉換灰階，儲存灰階 JPG，再用該張 JPG 執行偵測。轉換保留像素尺寸、方向與子目錄。若要獨立產出 PNG 或調整 gamma、contrast，可執行上表的 `prepare_ir_tone.py` 指令。紅外光下的鏡片反光、亮暗瞳孔及感測器噪聲需以原生 IR 影格驗證。

## 資料來源

- [Google MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) 提供預訓練權重，上方的設定指令會下載固定版本。
- [MPIIFaceGaze](https://doi.org/10.18419/DARUS-3240) 曾用於本機試跑，限非商業科學用途。資料、衍生影像及標註應依各自的授權保存。
- [Ultralytics YOLO Pose 標註格式](https://docs.ultralytics.com/datasets/pose/) 可對照欄位與資料集配置。

本 repo 僅收錄工具程式碼、設定腳本及說明。資料集、輸入影像、模型權重與測試輸出另外保存。
