# Week4 实验报告｜从车载图像建立 ORB 特征对应

**项目 1：基于小车的 ORB-SLAM 视觉定位系统**

| 项目 | 内容 |
| --- | --- |
| 姓名 | 刘子恒 |
| 学号 | 2025010067 |
| 班级 | 2025 届 CS2 |
| 组别 | 组 1 |
| 实验日期 | 2026-12-21 |
| 最后更新 | 2026-12-21 |
| 文档版本 | `final`（提交版） |
| 覆盖任务 | 任务 1 读取与 ORB；任务 2 手写汉明距离与双向一致性；任务 3 A–C 复测与点对交付 |
| 个人仓库 | <https://github.com/Ziheng-Liu1/work_2025010067> |

> 本周没有使用示意图或伪造输出。所有数值、无损帧、关键点图、连线图、CSV 和读回结果，均由实际读取教师发放的 `project1_camera_loop.bag` 后计算生成。输入包 SHA-256 与任务书给出的值完全一致。实际运行环境及与原计划的差异见 1.3 节。

## 1. 任务、材料与运行环境

### 1.1 本周任务拆解

| 任务 | 核心要求 | 本仓库对应结果 |
| --- | --- | --- |
| 任务 1 | 核对话题和消息数；`image0` 与 `camera_info` 按 `header.stamp` 精确配对；保存 A=162、B=174、C=199 的无损 PNG；按 BGR 转灰度并用 ORB（`nfeatures=1000`、`WTA_K=2`，其余默认）提取特征 | [frames.json](../frames.json)、[bag_audit.json](../bag_audit.json)、三张帧 PNG、[orb_features.npz](../features/orb_features.npz)、三张关键点图 |
| 任务 2 | 自行实现汉明距离、最近邻和双向一致性；距离并列取较小特征编号；给出候选/保留/剔除数和筛选前后连线图；比较保留与剔除样例的局部纹理；独立核对距离 | [task2_match.py](../code/task2_match.py)、[match_pairs_ab.csv](../matches/match_pairs_ab.csv)、筛选前后连线图、[texture_examples.png](../imgs/texture_examples.png)、读回日志 |
| 任务 3 | 固定 A 与提取参数，改测 C；比较 A–B（12 帧）与 A–C（37 帧）的保留率、位移中位数与分布；交付 A–C 点对表 | [task3_compare.py](../code/task3_compare.py)、[match_pairs.csv](../matches/match_pairs.csv)、[comparison.json](../matches/comparison.json)、A–C 连线图与位移分布图 |
| 过程要求 | 记录一处调整、复测前后结果、运行日志和 OpenCV 版本 | 3.4 节；[tie_adjustment.log](../logs/tie_adjustment.log)；[task1_extract.log](../logs/task1_extract.log) 等 |

### 1.2 输入包、任务书与仓库边界

教师提供的原包为 `project1_camera_loop.bag`，位于本目录根下，大小为 **608,548,031 字节**（约 580.35 MiB），SHA-256 为：

```text
800e211820b4312325470c9653a8589960d1f41782dc99062a236a093c36ea1f
```

与任务书值一致。`image0` 与 `camera_info` 消息数为 **1248 / 1249**，包总消息数 **2497**，包时长 **100.648762566 s**（`2026-12-16T09:23:48.251768Z` 至 `2026-12-16T09:25:28.900530Z`）。

按任务书要求，仓库不提交原包，只记录：

- 文件名：`project1_camera_loop.bag`；
- 校验值：上面的 SHA-256 及 608,548,031 字节大小；
- 本地放置方法：放在 `Week4/` 根目录，与 `code/`、`doc/` 同级（`.gitignore` 已排除该文件）。读取前可用 `Get-FileHash ... -Algorithm SHA256` 核对。

任务书原件为 [Week4任务要求.md](<../Week4任务要求.md>)。

### 1.3 实际运行环境与原计划的差异

| 角色 | 本轮实际配置 |
| --- | --- |
| 宿主系统 | Windows 11（10.0.26100），AMD64 |
| Python | 3.12.14 |
| OpenCV | **4.11.0**（`opencv-python-headless`） |
| NumPy | 2.2.6 |
| 包读取 | `rosbags` 0.11.11，使用其 `Stores.ROS1_NOETIC` 类型系统离线反序列化 ROS1 包 |
| 绘图 | Matplotlib 3.11.2、Pillow 13.0.0 |
| ROS | 本机未安装 ROS Noetic；任务只需离线读包，未启动 ROS 节点 |

**环境差异说明。** 原计划继续使用 Week1 建好的 Ubuntu 20.04 + ROS Noetic 虚拟机。本轮启动时 VirtualBox 7.2.22 报 `supR3HardenedWinReSpawn`（错误 -104），宿主 `VirtualizationBasedSecurityStatus=2`，VBS/Hyper-V 正在运行。为了不修改宿主机安全设置，本轮没有绕过该限制，而是在 Windows 宿主机上完成了全部读包、OpenCV 和匹配计算。代价是：没有 ROS Noetic 原生 `rosbag` 环境和 Ubuntu 终端截图；OpenCV 版本与任务书文档示例的 4.2.0 不同。任务书并未限定操作系统或 OpenCV 小版本，且本报告已经完整记录实际版本、算法参数和运行日志。换到 Ubuntu 后安装 [requirements.txt](../code/requirements.txt) 并运行 [run_all.py](../code/run_all.py) 即可复算。

尽管运行在宿主机，本周所有步骤均为真实执行，没有使用示意值；无损 PNG 与从包中解码得到的 BGR 数组做过逐像素相等检查，CSV 和 NPZ 也在最后重新读回验证。本轮依赖要求 Python 3.11+（`rosbags 0.11.11` 要求 Python ≥ 3.10）；Week1 虚拟机中的 Python 3.8 不能直接安装本组依赖，若必须在该 VM 中复跑，需要另装兼容版本的 `rosbags`/Matplotlib，或改用 ROS Noetic 的 `rosbag` 读取接口。

### 1.4 提交目录

```text
Week4/
├── code/                    读取、匹配、比较、调整审计、独立验证、绘图
├── frames/                  000162.png / 000174.png / 000199.png
├── features/                orb_features.npz、example_feature_A_idx0.json
├── matches/                 两组 CSV、候选 NPZ、统计与对照 JSON
├── imgs/                    关键点、候选/保留连线、局部纹理、位移分布
├── logs/                    各步骤日志、环境版本、读回证据、调整审计
├── doc/                     报告草稿与终稿
├── frames.json              帧清单
├── bag_audit.json           话题/配对审计
├── README.md                复现说明
└── project1_camera_loop.bag 教师原包（本地保留，不提交）
```

## 2. 任务 1：读取车载观测并提取特征

### 2.1 话题、消息数与时间基准

读取包后得到两个连接：

| 话题 | 消息类型 | 消息数 |
| --- | --- | ---: |
| `/ascamera_hp60c_ln_1/rgb/camera_info` | `sensor_msgs/msg/CameraInfo` | 1249 |
| `/ascamera_hp60c_ln_1/rgb/image0` | `sensor_msgs/msg/Image` | 1248 |

读取代码为 [task1_extract.py](../code/task1_extract.py)，完整审计结果在 [bag_audit.json](../bag_audit.json)。本文中的“第 n 帧”指**包内 `image0` 的读取顺序从 0 编号**；A、B、C 分别为第 162、174、199 帧。帧号与传感器采集时间不是一回事：帧号由消息顺序决定，采集时间由 `header.stamp` 给出。下文使用的时间戳均为 `header.stamp`，不是 bag 记录时间。

| 标签 | 帧号 | `header.stamp`（ns） | 采集时间（Asia/Shanghai） | 原图相对路径 | ORB 点数 |
| --- | ---: | ---: | --- | --- | ---: |
| A | 162 | 1797413041316726882 | 2026-12-16 17:24:01.316727 | [frames/000162.png](../frames/000162.png) | 996 |
| B | 174 | 1797413042288473581 | 2026-12-16 17:24:02.288474 | [frames/000174.png](../frames/000174.png) | 984 |
| C | 199 | 1797413044307722123 | 2026-12-16 17:24:04.307722 | [frames/000199.png](../frames/000199.png) | 954 |

A–B 的实际采集间隔为 **0.971746699 s**，A–C 为 **2.990995241 s**；两者帧号差分别是 12 和 37。

### 2.2 按 `header.stamp` 精确配对与“多一条”的处理

`image0` 与 `camera_info` 数量差 1，因此没有采用“同下标相减”或“按顺序第 k 条对第 k 条”的做法。实现如下：

1. 先读取所有 `camera_info`，建立 `stamp_ns -> info` 字典；若出现重复 stamp，直接报错。
2. 按读取顺序遍历每一条 `image0`，用 `stamp.sec * 1_000_000_000 + stamp.nanosec` 做精确查找。
3. 任一图像找不到完全相同 stamp 的标定，抛出命名明确的 `CalibrationMissingError`，报错中包含帧号和 stamp；不会用相邻帧标定顶替。
4. 图像全部配对成功后，再记录多出来的 `camera_info`，将其忽略，不用于改变任何帧号。它也不会改变 A/B/C 的编号。

实际结果：**1248 张图像全部找到同一 stamp 的 `camera_info`，缺失数为 0**；多出的 1 条 `camera_info` 位于最后（第 1248 条，0-based 序号 1248），stamp 为 `1797413128897752394 ns`，bag 时间为 `1797413128900530417 ns`，晚于最后一帧图像（最后图像 stamp 为 `1797413128815114221 ns`），因此判定为**尾随的额外标定**。程序会记录其序号、stamp 和“after_last_image”，然后忽略；这解释了为什么不能把它当成某帧的标定，也不能用它来平移帧号。

为验证“缺少标定时明确报错”，`verify_readback.py` 使用 A 帧真实 stamp 和空标定字典调用 `pair_info_by_stamp`，捕获到了 `CalibrationMissingError`，日志见 [verify_readback.log](../logs/verify_readback.log)。

### 2.3 图像、坐标系、内参与标定检查

三帧的 `image0` 消息字段相同：

| 字段 | 值 |
| --- | --- |
| 尺寸 | 640 × 480（宽 × 高） |
| 编码 | `bgr8`，每像素 3 字节，无填充 |
| `step` | 1920（= 640 × 3） |
| `is_bigendian` | 0 |
| `header.frame_id` | `color0` |
| 每帧像素数 | 307,200 |

所有 1249 条 `CameraInfo` 的标定字段完全一致：`width=640`、`height=480`、`frame_id=color0`、`distortion_model=plumb_bob`。`K` 为：

```text
K = [[573.6620483398438,   0.0,               326.9280090332031],
     [  0.0,               573.2322998046875, 239.8734588623047],
     [  0.0,                 0.0,                 1.0             ]]
D = [0, 0, 0, 0, 0]
R = I3
P = [[573.6620483398438, 0.0, 326.9280090332031, 0.0],
     [0.0, 573.2322998046875, 239.8734588623047, 0.0],
     [0.0, 0.0, 1.0, 0.0]]
```

即 `fx=573.6620`、`fy=573.2323`、`cx=326.9280`、`cy=239.8735`；`D` 五项全为 0，虽然模型字段是 `plumb_bob`，本包的畸变参数实际为零；`P` 的平移分量也为 0。图像与标定的 `frame_id` 一致，尺寸也一致。

每帧的读取与保存过程是：

- 按 `step` 从 `sensor_msgs/Image` 的原始字节还原 `(480, 640, 3)` 的 `uint8` 数组；本包是 `bgr8`，未做颜色通道交换；
- 以无损 PNG（压缩级别 3）保存原分辨率图像，不缩放、不裁剪、不增强；
- 立即用 `cv2.imread` 重新读取 PNG，与解码得到的 BGR 数组逐像素比较，三帧均完全相等；`frames.json` 中 `png_roundtrip_exact=true`；
- 灰度只在这一步之后用 `cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)` 生成，未用其他色彩顺序或直方图均衡。

### 2.4 ORB 参数、NPZ 与帧清单

ORB 调用严格为：

```python
orb = cv2.ORB_create(nfeatures=1000, WTA_K=2)
keypoints, descriptors = orb.detectAndCompute(gray, None)
```

其余参数保持 OpenCV 4.11.0 默认值：`scaleFactor=1.2`、`nlevels=8`、`edgeThreshold=31`、`firstLevel=0`、`patchSize=31`、`fastThreshold=20`、`scoreType=ORB::HARRIS_SCORE`；未传入 mask，没有 resize。A/B/C 分别得到 **996/984/954** 个关键点，描述子矩阵形状为 `(996, 32)`、`(984, 32)`、`(954, 32)`，类型为 `uint8`。`nfeatures=1000` 是上限，实际数量由图像和 ORB 响应决定，因此少于 1000 属正常结果。

特征产物为 [features/orb_features.npz](../features/orb_features.npz)，键和行对应关系如下：

| 键 | 含义 |
| --- | --- |
| `xy_A/B/C` | `N×2 float32`，`u=列`、`v=行`，原始 640×480 坐标 |
| `descriptors_A/B/C` | `N×32 uint8`，第 `n` 行对应 `xy` 第 `n` 行、对应关键点第 `n` 个 |
| `sizes/angles/responses/octaves_A/B/C` | 同一次 ORB 提取的底层 KeyPoint 字段 |
| `timestamp_ns_A/B/C` | 该帧的 `header.stamp`（ns） |
| `frame_indices`、`frame_labels`、`frame_timestamps_ns`、`image_paths` | A/B/C 帧号、标签、时间与相对路径 |

注意 `xy` 的坐标顺序是 `(u, v)`，即“列、行”；OpenCV 的 KeyPoint `pt` 也是这个顺序。CSV 中同样如此。访问任一特征可写：

```python
z = np.load("features/orb_features.npz", allow_pickle=False)
u, v = z["xy_A"][0]
d = z["descriptors_A"][0]
```

**任意一帧的一个具体例子（A，第 162 帧，编号/行号 0）：**

- 像素坐标：`u=338.0`（列），`v=331.0`（行），`header.stamp=1797413041316726882 ns`；
- 同编号描述子：`descriptors_A[0]`，32 字节（256 位），十六进制为

```text
58299eb58be83447a2b50ea1afb343daa32fe91004498200cae57723a2642f4b
```

该例也保存在 [example_feature_A_idx0.json](../features/example_feature_A_idx0.json)。

[frames.json](../frames.json) 是任务书要求的清单，包含：帧标签、帧号、原图相对路径、`header.stamp`（ns 和 UTC/Asia-Shanghai 可读形式）、bag 时间、640×480 尺寸、`frame_id=color0`、`K`、`D`、畸变模型、`R`、`P`、标定匹配方式、关键点数量、PNG 往返检查结果；顶层还包含 bag 的文件名/大小/SHA-256、话题计数、配对规则、额外标定记录、软件版本和 ORB 参数。

三帧的关键点标记图如下（2× 放大仅用于显示，坐标不加偏移；图中每个圆点对应 NPZ 中同一行的关键点）：

**A，frame 162，996 个关键点**

![A 帧 ORB 关键点](../imgs/keypoints_A.png)

**B，frame 174，984 个关键点**

![B 帧 ORB 关键点](../imgs/keypoints_B.png)

**C，frame 199，954 个关键点**

![C 帧 ORB 关键点](../imgs/keypoints_C.png)

## 3. 任务 2：自行实现匹配与往返检查

### 3.1 手写汉明距离、最近邻与双向规则

实现位于 [match_core.py](../code/match_core.py)，没有调用 `cv2.BFMatcher`、`cv2.FlannBasedMatcher` 或 `cv2.matchTemplate`。对两个 32 字节描述子，汉明距离为

```text
d_H(a, b) = Σ_{k=0}^{31} popcount(a[k] XOR b[k])
```

本实现对 A 的 `N_A` 个 `uint8` 描述子和 B 的 `N_B` 个描述子做 NumPy 异或，再用 256 项 `popcount` 查找表累加，得到 `N_A×N_B` 的 `int32` 距离矩阵。然后：

- 正向：对每个 A 编号 `i`，在 B 中取距离最小的编号 `j`；距离并列时取**较小 j**。每个 A 产生一条候选，候选总数就是 `N_A=996`，没有距离阈值或比值检验。
- 反向：对每个 B 编号 `j`，在 A 中取距离最小的编号 `i'`；并列时取**较小 i'**。
- 保留条件：`i` 的正向候选为 `j`，且 `j` 的反向结果为 `i`；否则剔除。

代码使用 `np.argmin` 完成最近邻。NumPy 的 `argmin` 返回最小值第一次出现的位置，对行（A→B）和列（B→A）而言就是并列时的较小特征编号。代码中保留了显式注释，并在独立验证里用一个含并列的 3×3 距离矩阵做了测试。

### 3.2 A–B 候选、保留与筛选前后连线

A–B 使用 A 的 996 个描述子与 B 的 984 个描述子；候选数 **996**，保留 **526**，剔除 **470**：

```text
保留率 = 526 / 996 = 0.5281124497991968 = 52.811245%
```

A→B 方向有 58 行出现“多个 B 同为最小距离”，B→A 方向有 48 列出现“多个 A 同为最小距离”。这些并列均按较小特征编号处理。A–B 保留点的汉明距离中位数为 27（p05=9，p95=57.75，最大 77）；作为参照，候选点的汉明距离中位数为 37（最大 99）。

筛选前后图如下。两图左、右图位置和缩放完全相同，**候选图是 A 的每条候选全部连线，保留图是同一批候选中通过互选的部分**，不是重新提取或重新匹配：

**筛选前：A 的每个编号一条候选，共 996 条（黄色线）**

![A-B 候选连线](../imgs/matches_ab_before.png)

**筛选后：同一批候选中保留 526 条（绿色线）**

![A-B 保留连线](../imgs/matches_ab_after.png)

图的标题给出了左右帧号、候选/保留数和保留率。连线长度和图中侧边拼接的 18 px 间隙只用于绘图；本节的候选/保留统计和任务 3 的位移统计没有使用绘制后的坐标。候选的全量数组（含 `keep`、正向/反向索引和距离矩阵）保存在 [ab_candidates.npz](../matches/ab_candidates.npz)，CSV 只写保留行：[match_pairs_ab.csv](../matches/match_pairs_ab.csv)（526 行，表头为任务书规定的 9 列）。

### 3.3 保留与剔除各一条：往返编号和三处局部纹理

样例选择规则写在 [ab_summary.json](../matches/ab_summary.json) 中：只考虑三处 64×64 纹理窗口都完整落在图内的记录；**保留样例**选汉明距离最接近保留点中位数（27）的一条；**剔除样例**选正向汉明距离最小的一条（最容易“看起来像”的误候选）。选择不使用后续几何真值。

| 角色 | 正向 A→B | B 反向结果 | 往返编号（A→B→A） | 正向/反向汉明 | A→B 第二小距离 | 坐标（u,v） |
| --- | --- | --- | --- | --- | ---: | --- |
| 保留 | A_50→B_92 | A_50 | 50→92→50 | 27 / 27 | 51 | A(346.0,293.0)，B(347.0,290.0) |
| 剔除 | A_305→B_273 | A_327 | 305→273→327 | 7 / 6 | 8 | A(327.6,162.0)，B(328.8,156.0)，A'(331.2,172.8) |

“三处局部纹理”在本报告中指：**A_i**（正向起点）、**B_j**（正向候选）和 **A_i'**（B_j 的反向最近邻结果）。保留样例中 `i'=i`，所以第三幅与第一幅是同一 A 位置；剔除样例中 `i'=327 ≠ 305`，三处纹理分别落在 A、B、A 三张图/三个位置。局部图如下：

![一条保留、一条剔除记录的三处局部纹理](../imgs/texture_examples.png)

从图上看：

- **保留样例 A_50↔B_92**：A 与 B 的灯管/顶棚高光图案一致，位移只有约 3.162 px（`(346,293)` 到 `(347,290)`），且 A→B 的第二小汉明距离为 51，远大于 27；B→A 又回到 50，所以通过双向检查。
- **剔除样例 A_305→B_273**：A_305 和 B_273 的光斑纹理非常相似，正向汉明只有 7，第二小距离也只有 8，说明描述子在这类低纹理高光上高度歧义；但 B_273 反向找的是 **A_327**（距离 6），不是 A_305，因此不满足互选。图中 A_305 和 A_327 是两个不同的光斑位置，B_273 更接近 A_327。

这说明“纹理看起来很像”不足以建立对应；双向一致性比单向汉明距离更严格，但它只检查描述子在两帧集合内的局部最近关系，仍不是几何可信的充分条件（见 3.6）。

### 3.4 一处调整：并列距离策略与复测前后

这是任务书要求记录的**一处调整**。初版为了快速得到最近邻，使用了

```python
j = np.argsort(dist, axis=1, kind="quicksort")[:, 0]
i = np.argsort(dist, axis=0, kind="quicksort")[0, :]
```

初版提交前对距离矩阵做审计时发现，同一最近距离可能对应多个特征编号；`quicksort` 不保证在相等距离上返回较小索引，而任务书明确要求“距离并列取较小编号”。因此改成 `np.argmin(D, axis=1)` / `np.argmin(D, axis=0)`，利用其“返回第一次出现”的定义保证较小特征编号。复测仍使用同一批 A/B/C 描述子、同一距离矩阵和同一互选规则，只改变并列时的选择策略。

复测前后结果（由 [pilot_tie_audit.py](../code/pilot_tie_audit.py) 重新计算，日志 [tie_adjustment.log](../logs/tie_adjustment.log)）：

| 比较 | 初版 argsort 保留 | 最终 argmin 保留 | 初版保留率 | 最终保留率 | 初版位移中位数 | 最终位移中位数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A–B | 525 | **526** | 52.710843% | **52.811245%** | 7.476501 px | 7.532960 px |
| A–C | 430 | **427** | 43.172691% | **42.871486%** | 14.079725 px | 14.245406 px |

被并列策略影响的索引并不少：A–B 的正向编号有 27 处、反向编号有 24 处不同，保留状态改变 19 行（+10/−9）；A–C 分别有 38、35 处不同，保留状态改变 13 行（+5/−8）。例如 A_32 到 B 的最小距离为 15，B_130、B_292、B_404 三个编号并列；初版 quicksort 取到 404，最终 `argmin` 取较小索引 130。A–C 中 A_19 的最小距离 16 在 C_424、C_580 间并列，初版取 580，最终取 424。

因此这次调整不是仅影响时间戳或日志的“装饰性修改”，而是的确改变了最终保留集合。最终 CSV 与所有统计均使用 `argmin` 版本；初版仅作为过程记录，见 [tie_adjustment.log](../logs/tie_adjustment.log) 与 [tie_adjustment.json](../logs/tie_adjustment.json)。

### 3.5 独立距离核对与 CSV 读回

独立核对没有使用 3.1 的查找表或 3 维 NumPy 距离矩阵，而是把两行 32 字节描述子分别转成 256 位大整数，做异或后调用 Python 的 `int.bit_count()`。至少对两组表的首行和两条纹理样例都做了这种核对：

- A–B CSV 首行：A_4→B_70，CSV 汉明 19。A 描述子为

```text
12706da902c259013465d7a393078278769dbf900f986554c2a1bac12582a472
```

B_70 描述子为

```text
12306e2902c219013565c7a793178258769ded900f98e544c2a1bad12d802472
```

两者异或为

```text
0040038000004000010010040010002000005200000080100000001008028000
```

按字节求 popcount 之和得到 **19**，与 CSV 一致。再用独立的 Python 整数穷举验证：在全部 B 描述子中最近的编号是 70，在全部 A 描述子中 B_70 最近的是 4，双向一致。

- A–C CSV 首行：A_0→C_473，CSV 汉明 53；独立整数异或与穷举最近邻同样得到 53 和 0→473→0。
- 两条纹理样例的独立汉明距离分别为 27（保留）和 7（剔除），与汇总一致。

首行按编号从保存的原图 PNG 中读回像素（取 `round(u), round(v)` 作为中心像素，坐标顺序为列、行）：

| 表 | CSV 行 | CSV 坐标（u,v） | 原图中心像素 BGR |
| --- | --- | --- | --- |
| A–B | A_4→B_70，H=19 | A(63,160)，B(47,143) | A: `[167,167,167]`；B: `[177,179,179]` |
| A–C | A_0→C_473，H=53 | A(338,331)，C(339.840027,322.559998) | A: `[18,19,17]`；C: `[46,49,53]` |

坐标是从 NPZ 的 `xy_<label>[idx]` 直接读出并与 CSV 逐行比对的；PNG 是从包中解码的 BGR 数组逐像素回写后的文件。完整机器可读证据见 [readback_evidence.json](../logs/readback_evidence.json) 和 [verify_readback.log](../logs/verify_readback.log)。两组表全部 953 行（526+427）的逐行读回结果见第 5 节。

### 3.6 为什么“互选仍可能出错”

互选只回答一个局部问题：在当前两张图的描述子集合里，A_i 最近的 B 是 B_j，且 B_j 最近的 A 又恰好是 A_i。它不包含以下任何约束：

1. 没有几何约束：不使用极线、单应、视差范围、运动方向或重投影误差；描述子上“最像”的点可能位于图像中完全不同的物理位置。
2. 没有全局唯一性：互选是逐对进行的一对一局部检查；不同 A 可以在同一轮中独立地形成各自的候选，重复纹理（灯管、格栅、海报、窗格、地砖）很容易互相“交换”。
3. 低纹理和高光会造成描述子歧义：3.3 的剔除样例中，A_305 到 B_273 的正向汉明只有 7，第二小距离 8，但 B_273 反查的是另一个光斑 A_327。外观相似不等于物理相同。
4. 阈值和比值检验不属于 Week4 的指定规则；即使附加 ratio test，也只能减少歧义，不能替代几何检验。

实际数值也说明互选会把明显偏离主体的对应留在表中：A–B 保留点位移中位数为 7.533 px，p95 为 38.724 px，但有 **17** 个保留点超过 100 px、**8** 个超过 300 px，最大 568.970 px；A–C 保留点中位数为 14.245 px，p95 已到 196.518 px，有 **39** 个超过 100 px、**18** 个超过 300 px，最大 612.395 px。它们与主体位移分布明显不一致，高度可疑。具体是哪一条需要 Week5 做基础矩阵/单应矩阵几何检验才能判定；**暂时不能把这些对应点当作地图点**。

## 4. 任务 3：比较间隔并交付两组点对

### 4.1 固定 A，改测 B→C

A 仍使用同一个 `features/orb_features.npz` 中的 `xy_A`、`descriptors_A`，没有重新提取 A、没有改变 `nfeatures=1000/WTA_K=2`，也没有缩放。只把第二帧从 B 换成 C（第 199 帧，954 个特征），重新运行手写汉明距离、最近邻、互选和位移统计。

位移的定义是保留点在两张**原图各自坐标**中的欧氏距离：

```text
d_px = sqrt((u2 - u1)^2 + (v2 - v1)^2)
```

其中 `u1,v1` 来自 A，`u2,v2` 来自 B 或 C，均为原图坐标；不使用任何拼图偏移、标题栏高度或缩放系数。位移只对通过互选的保留点统计。

### 4.2 A–B 与 A–C 对照

| 指标 | A–B | A–C |
| --- | ---: | ---: |
| 帧号差（帧） | 12 | 37 |
| 采集时间差（s） | 0.971746699 | 2.990995241 |
| 候选数 | 996 | 996 |
| 保留数 | 526 | 427 |
| 剔除数 | 470 | 569 |
| 保留率（保留/候选） | **52.811245%** | **42.871486%** |
| 保留点位移中位数 | **7.532960 px** | **14.245406 px** |
| 位移 p25 / p75 | 3.591532 / 14.866069 px | 2.505457 / 48.870370 px |
| 位移 p90 / p95 | 23.789895 / 38.723657 px | 78.321638 / 196.518072 px |
| 位移最大值 | 568.969646 px | 612.394756 px |
| 保留点汉明中位数 | 27.0 | 32.0 |
| 保留点汉明 p95 / 最大 | 57.75 / 77 | 65.0 / 84 |

两个候选集都从 A 的 996 个特征出发，因此候选数都是 996；变化的是第二帧和互选结果。A–C 的保留率比 A–B 低 9.94 个百分点，位移中位数约是 A–B 的 1.89 倍，p95 约是 5.07 倍，说明间隔变大后对应点的外观和几何一致性都变差。A–C 的候选汉明中位数为 49（A–B 为 37），也反映外观相似度下降。

A–C 保留点连线图：

![A-C 保留连线](../imgs/matches_ac.png)

全部 A–C 保留点对在 [match_pairs.csv](../matches/match_pairs.csv)（427 行）。表头与 A–B 完全一致：

```text
image_a,image_b,idx_a,idx_b,u_a,v_a,u_b,v_b,hamming
```

其中 `image_b` 指向 C 的 `frames/000199.png`。A–B 表为 [match_pairs_ab.csv](../matches/match_pairs_ab.csv)，`image_b` 指向 B。

### 4.3 位移分布

![保留点像素位移分布](../imgs/displacement_distribution.png)

分布有三个特征：

1. **主体集中在较小位移**。A–B 的半数保留点在 7.53 px 以内，A–C 为 14.25 px；A–B 的 p95 只有 38.72 px。
2. **有明显的长尾/异常大位移**。A–B 有 3 个零位移、17 个 >100 px、8 个 >300 px；A–C 有 28 个零位移、39 个 >100 px、18 个 >300 px。A–C 的 p99 已达 518.46 px，最大值 612.39 px。大位移点与主体分布不连续，不能简单用“运动变快”解释；它们包含了疑似错误对应。
3. **A–C 的 p25 反而比 A–B 小**（2.51 px 对 3.59 px），A–C 的零位移点更多（28 对 3）。因此只看中位数会说“A–C 更难”，但分布内部其实混杂了两类点：一类几乎不动/位移很小，另一类错得很远。中位数和 p95 必须一起看。

A–B 的位移均值为 20.39 px、标准差 65.18 px；A–C 均值为 46.23 px、标准差 96.94 px，标准差远大于均值，进一步说明分布右偏、受长尾影响大。全部数值由 [task3_compare.py](../code/task3_compare.py) 写入 [comparison.json](../matches/comparison.json)；图由原始坐标数组直接生成，不包含任何拼图坐标。

### 4.4 A–C 首行读回

A–C 的 `match_pairs.csv` 首行为 A_0→C_473，CSV 中：

```text
image_a=frames/000162.png, image_b=frames/000199.png,
idx_a=0, idx_b=473, u_a=338.000000, v_a=331.000000,
u_b=339.840027, v_b=322.559998, hamming=53
```

按 `idx_a=0` 从 `orb_features.npz` 读回 `xy_A[0]=(338,331)`、`descriptors_A[0]`；按 `idx_b=473` 读回 C 的坐标和描述子。独立整数异或和穷举最近邻得到 `0→473→0`、汉明 53；A 中心像素 BGR 为 `[18,19,17]`，C 中心像素 BGR 为 `[46,49,53]`。完整记录见 [readback_evidence.json](../logs/readback_evidence.json)。

### 4.5 优先尝试哪一对

**优先尝试 A–B。** 理由不是“保留点更多就更好”，而是：

- A–B 的时间间隔更短（0.972 s 对 2.991 s，帧号差 12 对 37），车体在两帧间的运动更小，描述子匹配假阳性通常更少；
- A–B 保留率更高（52.811% 对 42.871%），说明更多候选能通过双向一致性；
- A–B 保留点位移中位数更低（7.533 px 对 14.245 px），p95 更低（38.724 px 对 196.518 px），主体对应更符合稳定的小位移；
- 但 A–B 仍有 17 个 >100 px、8 个 >300 px 的保留点，不能把 A–B 当作已经几何正确的对应。A–C 则用于检验更长时间间隔下特征/匹配性能的退化，适合作为任务书要求的“从 B 换到 C 复测”。

Week5 应先用 A–B 做几何检验，再把同样的几何流程用于 A–C，而不是反过来在长间隔、高错误率的结果上先调阈值。

## 5. 读回、独立核对与交付检查

最终读回与验证由 [verify_readback.py](../code/verify_readback.py) 执行，日志见 [verify_readback.log](../logs/verify_readback.log)，机器可读证据见 [readback_evidence.json](../logs/readback_evidence.json)。检查结果：

| 检查 | 方法 | 结果 |
| --- | --- | --- |
| CSV 表头 | 与任务书 9 列逐字符比较 | 两表均通过 |
| 行数与保留数 | 读回行数对比 `ab_summary.json` / `ac_summary.json` | A–B 526，A–C 427，匹配 |
| 唯一性 | 同一张表内 `idx_a`、`idx_b` 不重复 | 通过 |
| 索引合法性 | 编号在 NPZ 行数范围内，且候选 dump 中 `keep=true`、正向/反向编号一致 | 全部 953 行通过 |
| 坐标 | CSV 的 `u/v` 与 NPZ 对应行比对，误差 < 1e-5 px | 全部通过 |
| 原始像素 | 从保存的 PNG 读取约化中心像素 BGR | 首行已列为证据 |
| 汉明距离 | 对全部 953 行使用整数异或+`bit_count` 重算 | 全部与 CSV 一致 |
| 独立最近邻 | 对两表首行，用 Python 整数与全部描述子穷举正/反向最近邻 | A_4→B_70→A_4，H=19；A_0→C_473→A_0，H=53 |
| 并列策略 | 合成 3×3 距离矩阵检查正/反向最小值并列 | 返回较小索引，均通过 |
| 缺失标定 | 用真实 A stamp + 空标定字典调用配对函数 | 抛出 `CalibrationMissingError`，未静默补配 |
| 清单 | 检查 A/B/C 字段、图像路径、关键点数与 NPZ 行数 | 通过 |

`tf`、`K`、`D`、畸变模型、软件版本和参数均在 [frames.json](../frames.json) 中；话题计数、配对规则和尾随额外观测在 [bag_audit.json](../bag_audit.json) 中。所有 953 行全部读回通过，不只是抽样一行；原报要求的“两表各读回一行”是其中被单独列出的最小证据。

## 6. 问题、限制与 Week5 衔接

### 6.1 本轮遇到的问题与处理

| 问题 | 处理 |
| --- | --- |
| 两路消息数 1249/1248 相差一条 | 使用 `header.stamp` 精确字典配对；1248 张图像全部匹配；尾随有效 `camera_info` 记录后忽略，不平移帧号 |
| 缺少对应标定会怎样 | `pair_info_by_stamp` 抛出带帧号/stamp 的 `CalibrationMissingError`；用真实 A stamp 做过触发测试 |
| 并列最近邻 | 发现 58/48（A–B）和 65/66（A–C）个方向存在并列；初版 argsort 不满足“取较小索引”，改为 `argmin` 并复测，详见 3.4 |
| 无损保存 | 解码 `Image.data` → BGR 数组 → PNG → 重新读回逐像素比较，三帧全部相等 |
| 互选样例纹理选择 | 只选三处 64×64 窗口都在图内的记录；保留样例取中位数附近，剔除样例取最小正向汉明的“最容易误认”记录 |
| 虚拟化环境 | 宿主 VBS 阻止 VirtualBox；改在 Windows 宿主机实际运行，版本与限制如实记录 |

### 6.2 限制

- 本轮未使用 ROS Noetic / Ubuntu 终端，也未提供 Ubuntu 虚拟机截图；所有输入读取和计算在 Windows 11 + Python 3.12 + rosbags 0.11.11 上完成。OpenCV 为 4.11.0，任务书参考文档为 4.2.0；ORB 的调用参数遵循任务书，但不同 OpenCV 版本的内部实现细节可能有差异，故绝对点数和匹配数只对应本报告记录的版本。换到同依赖的 Linux 环境可复算。
- 没有人工标注的几何真值，不能精确统计“错误匹配率”；本文用位移分布、局部纹理和独立距离判断风险，不下“这些点一定是真/假”的绝对结论。
- 互选没有几何检验，也没有使用 ratio test；因此 Week4 的点对只能视为“描述子层面的候选对应”，不能当作地图点或位姿初值。
- 大位移保留点很多，仅靠 Week4 的计数不能回答“哪一对运动恢复正确”；下一周必须做基础矩阵/单应矩阵和重投影误差检验。

### 6.3 与 Week5 的衔接

Week5 的输入已经是两份规范的 CSV、两张帧图和完整的 NPZ。建议：

1. 先对 A–B 做基础矩阵 RANSAC 或单应矩阵检查，记录内点数、重投影误差与秩；再对 A–C 复测同一流程；
2. 将 Week4 的 `idx_a/idx_b` 作为几何检验的输入编号，避免按图像坐标四舍五入后再次匹配；
3. 用 A–B 的几何内点建立初始相对位姿，A–C 只作为长间隔对照；
4. 在 Week5 前不要把这些点写入地图或当作真实 3D 点。

## 附录 A：运行方法与文件索引

在 `Week4/` 根目录：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\code\requirements.txt
.\.venv\Scripts\python.exe .\code\run_all.py
```

`run_all.py` 会依次执行 `task1_extract.py`、`task2_match.py`、`task3_compare.py`、`pilot_tie_audit.py`、`verify_readback.py`，并把总输出写入 [logs/run_all.log](../logs/run_all.log)。单独运行：

```powershell
python code\verify_readback.py
python code\pilot_tie_audit.py
```

主要文件：

| 文件 | 用途 |
| --- | --- |
| [frames.json](../frames.json) | 帧清单：时间戳、相对路径、K/D、模型、尺寸、软件版本、ORB 参数 |
| [bag_audit.json](../bag_audit.json) | 话题计数、尾随 camera_info、精确配对审计 |
| [orb_features.npz](../features/orb_features.npz) | 三帧坐标/描述子/KeyPoint 字段 |
| [match_pairs_ab.csv](../matches/match_pairs_ab.csv) | A–B 保留点对，526 行 |
| [match_pairs.csv](../matches/match_pairs.csv) | A–C 保留点对，427 行 |
| [comparison.json](../matches/comparison.json) | 两组数量/保留率/位移/时间差对照 |
| [verify_readback.log](../logs/verify_readback.log) | 全量读回、独立距离、缺失标定、并列策略检查日志 |

日志中保留了 Python、OpenCV、NumPy、rosbags 等版本，完整版本也在 [logs/environment.txt](../logs/environment.txt) 和 [logs/environment.json](../logs/environment.json)。

## 附录 B：参考资料

- 任务书：[Week4任务要求.md](<../Week4任务要求.md>)
- OpenCV ORB 参数与接口：<https://docs.opencv.org/4.2.0/db/d95/classcv_1_1ORB.html>
- OpenCV 匹配教程（仅作接口参考；本实现未调用 BFMatcher）：<https://docs.opencv.org/4.2.0/dc/dc3/tutorial_py_matcher.html>
- `sensor_msgs/CameraInfo` 字段说明：<https://raw.githubusercontent.com/ros/common_msgs/noetic-devel/sensor_msgs/msg/CameraInfo.msg>
- `sensor_msgs/Image` 字段说明：<https://raw.githubusercontent.com/ros/common_msgs/noetic-devel/sensor_msgs/msg/Image.msg>
- NumPy `bitwise_xor`：<https://numpy.org/doc/stable/reference/generated/numpy.bitwise_xor.html>
- Python `int.bit_count`：<https://docs.python.org/3/library/stdtypes.html#int.bit_count>

## 附录 C：修订记录

- 2026-12-21：完成教师 bag 的话题与 SHA-256 核对、1248 张图像与 1249 条标定的精确配对、A/B/C 无损帧和 ORB 提取。
- 2026-12-21：完成手写汉明距离、双向最近邻、连线图、保留/剔除纹理样例和 A–C 复测。
- 2026-12-21：根据任务书“并列取较小特征编号”把初版 argsort 改为 `argmin`，复测后 A–B 保留数 525→526、A–C 430→427；此调整及其影响已写入 3.4 节。
- 2026-12-21：完成两表 953 行全量读回、独立整数异或核对、缺标定报错测试，形成 `final` 版本。
