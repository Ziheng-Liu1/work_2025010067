#!/bin/bash
# 任务 1 里用到的练习素材（纯文本，便于 grep -rn 演示）
# 生成：./make_practice_files.sh

mkdir -p ~/week2_task1/demo/subdir
cd ~/week2_task1/demo || exit 1

cat > notes.txt <<'EOF'
Week2 Linux 练习笔记
ROS Noetic 的安装源需要配置 apt
turtlesim 是 ROS 自带的二维仿真器
rostopic 用来查看和发布话题
EOF

cat > subdir/todo.txt <<'EOF'
TODO 1: 练习 ls / cd / cp / mv / rm
TODO 2: 练习 grep -rn 搜索关键字
TODO 3: 练习 ps 与 kill
EOF

cat > subdir/ros.txt <<'EOF'
roscore 启动 ROS Master
rosrun 运行单个节点
roslaunch 用 launch 文件启动多个节点
EOF

echo "created:"; find ~/week2_task1 -type f | sort
