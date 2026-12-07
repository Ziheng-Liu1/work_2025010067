#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
beginner_tutorials/scripts/hello_ros.py
Week2 任务 4.3：第一个 ROS 节点（Python）
运行：rosrun beginner_tutorials hello_ros.py
"""
import rospy


def main():
    # anonymous=True：节点名冲突时自动加时间戳后缀，允许多开
    rospy.init_node('hello_ros', anonymous=True)
    rospy.loginfo('Hello World from hello_ros.py (ROS Noetic + Python 3)')
    rospy.loginfo('节点名: %s', rospy.get_name())
    rospy.loginfo('当前 ROS 时间: %s', rospy.get_rostime())


if __name__ == '__main__':
    try:
        main()
    except rospy.ROSInterruptException:
        pass
