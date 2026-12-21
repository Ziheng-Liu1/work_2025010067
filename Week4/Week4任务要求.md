# Week 4 任务书｜从车载图像建立 ORB 特征对应

项目 1 · 基于小车的 ORB-SLAM 视觉定位系统

## 一、课程目标

让程序从 DT-mini 的 HP60C 录包中找到两帧里可能对应的像素。下一周要从这些点恢复相机运动，因此每个点都要能追到原图、采集时间和描述子。

**统一输入**　使用教师发放的 project1_camera_loop.bag（2026-12-16，约 580.4 MiB，1248 张图像、1249 条标定）。按包内 image0 消息的读取顺序从 0 编号，A、B、C 固定取 162、174、199。全班使用原始分辨率，ORB 设置 nfeatures=1000、WTA_K=2，其余默认。无需个人拍照或自行录包。原包 SHA-256 为 800e211820b4312325470c9653a8589960d1f41782dc99062a236a093c36ea1f。

## 二、教学内容

1. **车载图像与 ORB 特征。** 区分包内顺序、传感器采集戳与特征编号，理解关键点与描述子的行对应关系。
2. **汉明距离与双向最近邻。** 用异或统计不同的位，检查正向候选能否反向找回原编号。
3. **帧间隔与对应点质量。** 比较保留率、位移和空间分布，分清外观相似与几何可信的区别。

## 三、三项必做任务

### 任务 1｜读取车载观测并提取特征

检查话题和消息数。读取 /ascamera_hp60c_ln_1/rgb/ 下的 image0 与 camera_info，按 header.stamp 精确配对，解释两路消息数相差一条时如何处理。检查坐标系、尺寸、编码和内参。将原帧保存为无损 PNG，按 BGR 转灰度。调用 ORB，保存像素坐标与同次提取的描述子，在三帧上标出关键点。

**提交与检查**　提交读取代码、frames.json、三帧特征图及 NPZ。清单包含帧号、原图相对路径、纳秒时间戳、尺寸、坐标系、K、D、畸变模型、软件版本和参数。从任一帧指出一个像素及同编号的描述子。缺少对应标定时明确报错。

### 任务 2｜实现匹配与往返检查

对 A–B 自行实现汉明距离、最近邻和双向一致性筛选。可用 NumPy 基础运算。距离并列取较小编号。按 A 的编号遍历，每个 A 点产生一个候选。保留条件是 A 的 i 找到 B 的 j，且 j 反查仍得到 i。

**提交与检查**　提交源码、候选总数、保留数、剔除数及同一批候选的筛选前后连线图。各选一条保留和剔除记录，列出往返编号并比较三处局部纹理。用独立距离计算核对至少一条，说明为什么互选仍可能出错。

### 任务 3｜比较间隔并交付两组点对

固定 A 和提取参数，从 B 换到 C 复测。比较相隔 12 帧与 37 帧的结果。分别记录候选数、保留数、保留率、保留点像素位移中位数和分布。保留率等于保留数除以候选数。位移在两张原图各自坐标中计算，不含拼图偏移。

**提交与检查**　提交 A–C 连线图、对照表、A–B 的 match_pairs_ab.csv 和 A–C 的 match_pairs.csv。两表列名统一为

~~~text
image_a,image_b,idx_a,idx_b,u_a,v_a,u_b,v_b,hamming
~~~

表中第二幅图由 image_b 指定，A–C 表此列指向 C。u 为列、v 为行。两表各读回一行，按编号核对原像素和距离。说明优先尝试哪一对以及理由。Week5 用几何检验判断，暂不把匹配点当作地图点。

## 四、提交与评价

按任务 1～3 分别检查数据可追溯性、双向逻辑正确性、对照与读回证据。特征总数和匹配数用于解释结果，不按数量排名。保留自己的运行日志与 OpenCV 版本。

1. 独立完成。在个人 GitHub 仓库的 Week4/ 提交代码、日志、报告及必要结果。原包由教师统一分发，仓库只记录文件名、校验值与本地放置方法。
2. 报告用相对路径引用图片，写清运行方法和核对依据。草稿为 `team_姓名_week4_draft.md`，终稿为 `team_姓名_week4_final.md`。记录一处调整的理由和复测前后结果。
3. 本人将完整作业打包交组长，组长收齐后统一发到老师指定的邮箱。

---

## 五、参考资料

- **任务 1**　[OpenCV · ORB 参数](https://docs.opencv.org/4.2.0/db/d95/classcv_1_1ORB.html) · [CameraInfo · 尺寸与内参](https://raw.githubusercontent.com/ros/common_msgs/noetic-devel/sensor_msgs/msg/CameraInfo.msg) · [读图接口](https://docs.opencv.org/4.2.0/d4/da8/group__imgcodecs.html) · [ROS 图像字段](https://raw.githubusercontent.com/ros/common_msgs/noetic-devel/sensor_msgs/msg/Image.msg) · [rosbag 读取](https://docs.ros.org/en/noetic/api/rosbag/html/python/rosbag.bag.Bag-class.html)
- **任务 2**　[OpenCV · Hamming、匹配索引与绘图](https://docs.opencv.org/4.2.0/dc/dc3/tutorial_py_matcher.html) · [按位异或](https://numpy.org/doc/stable/reference/generated/numpy.bitwise_xor.html) · [展开二进制位](https://numpy.org/doc/stable/reference/generated/numpy.unpackbits.html)
- **任务 3**　[CSV 写表](https://docs.python.org/3/library/csv.html#csv.DictWriter) · [CSV 读表](https://docs.python.org/3/library/csv.html#csv.DictReader) · [两视图几何](https://docs.opencv.org/4.2.0/d9/d0c/group__calib3d.html)
