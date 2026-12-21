# Week 4｜从车载图像建立 ORB 特征对应

项目 1 · 基于小车的 ORB-SLAM 视觉定位系统

本目录完成 Week4 的三项必做任务：从 `project1_camera_loop.bag` 读取 `image0` 与 `camera_info`，按 `header.stamp` 精确配对，提取并保存 A=162、B=174、C=199 三帧的 ORB 特征；自行实现汉明距离、最近邻与双向一致性检查；比较 A–B（12 帧）与 A–C（37 帧）并读回验证两组点对。

## 环境

- Windows 11（宿主），Python 3.12.14
- OpenCV **4.11.0**（`opencv-python-headless`）
- NumPy 2.2.6
- `rosbags` 0.11.11（读取 ROS1 包，无需本机安装 ROS）
- Matplotlib 3.11.2

本轮 Ubuntu 20.04 / VirtualBox 虚拟机受宿主 VBS（基于虚拟化的安全性）阻止，无法启动；因此本周实际运行在 Windows 宿主机。报告 1.3 节如实记录了这一点。任务书只规定输入包与算法设置，没有限定操作系统；代码使用纯 Python/OpenCV/rosbags，换到装有 Python 3.11+ 和相同依赖的 Linux 环境可直接运行。Week1 虚拟机中的 Python 3.8 不能直接安装本组依赖，若要在该 VM 中复跑，需要另装兼容版本的 `rosbags`/Matplotlib，或改用 ROS Noetic 的 `rosbag` 读取接口。

## 放置输入包

教师分发的原包不进入仓库。请将它放在本目录根下：

```text
Week4/
├── project1_camera_loop.bag        # 本地放置，不提交
├── code/
├── doc/
└── ...
```

核对命令（Windows PowerShell）：

```powershell
Get-FileHash .\project1_camera_loop.bag -Algorithm SHA256
Get-Item .\project1_camera_loop.bag | Select-Object Length
```

应为 `800e211820b4312325470c9653a8589960d1f41782dc99062a236a093c36ea1f`，大小 `608548031` 字节（约 580.4 MiB）。`bag_sha256.json` 和 `frames.json` 也保存了同一校验值和来源信息。

## 复现

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\code\requirements.txt
.\.venv\Scripts\python.exe .\code\run_all.py
```

也可以逐项运行：

```powershell
python code/task1_extract.py
python code/task2_match.py
python code/task3_compare.py
python code/pilot_tie_audit.py
python code/verify_readback.py
```

脚本从自己的目录向上找到 Week4 根目录，不依赖当前工作目录；所有写入都使用相对路径。

## 目录

```text
Week4/
├── code/                         # 读取、匹配、比较、调整审计、验证
│   ├── task1_extract.py
│   ├── task2_match.py
│   ├── task3_compare.py
│   ├── match_core.py             # 手写汉明距离/最近邻/互选
│   ├── pilot_tie_audit.py        # 并列策略调整前后对照
│   ├── verify_readback.py
│   ├── render_utils.py
│   ├── common.py
│   └── requirements.txt
├── frames/                       # 000162.png / 000174.png / 000199.png（无损）
├── features/
│   ├── orb_features.npz          # 坐标 + 描述子 + KeyPoint 字段
│   └── example_feature_A_idx0.json
├── frames.json                   # 帧清单（时间戳、K/D、软件版本、参数）
├── bag_audit.json                # 话题计数与精确配对审计
├── matches/
│   ├── match_pairs_ab.csv
│   ├── match_pairs.csv           # A–C
│   ├── ab_candidates.npz/ac_candidates.npz
│   ├── ab_summary.json/ac_summary.json
│   ├── comparison.json
│   └── selected_examples_ab.json
├── imgs/                         # 关键点、连线、纹理、位移分布图
├── logs/                         # 各阶段日志、环境、读回证据
└── doc/
    ├── team_刘子恒_week4_draft.md
    └── team_刘子恒_week4_final.md
```

## 关键结果

| 项目 | A–B（12 帧） | A–C（37 帧） |
| --- | ---: | ---: |
| 候选数 | 996 | 996 |
| 保留数 | 526 | 427 |
| 剔除数 | 470 | 569 |
| 保留率 | 52.811% | 42.871% |
| 保留点位移中位数 | 7.533 px | 14.245 px |

- A-B 保留点位移 p95 为 38.724 px，最大 568.970 px；A-C p95 为 196.518 px，最大 612.395 px。互选仍会把远大于主体分布的对应留在表中，Week5 必须做几何检验，当前不把这些点当作地图点。
- 最终规则为 `np.argmin` 实现“距离并列取较小编号”。初版用 `np.argsort(..., kind="quicksort")` 时 A-B 保留 525（现 526）、A-C 保留 430（现 427）；详见 `logs/tie_adjustment.log` 与报告 2.4 节。
- 两组 CSV 共 953 行均由 `verify_readback.py` 读回：列名、坐标、NPZ 行号与独立整数异或→`bit_count` 的汉明距离全部通过；还独立穷举确认了首行的正反向最近邻。

## 报告与提交

终稿：[doc/team_刘子恒_week4_final.md](<doc/team_刘子恒_week4_final.md>)
草稿：[doc/team_刘子恒_week4_draft.md](<doc/team_刘子恒_week4_draft.md>)

原包、`.venv` 和 `__pycache__` 均由 `.gitignore` 排除。`Week4任务要求.md` 为教师下发的任务书副本。
