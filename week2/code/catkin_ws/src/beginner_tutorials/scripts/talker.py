#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
beginner_tutorials/scripts/talker.py
Week2 任务 4.4：发布者 Publisher
每 0.1s 向 /chatter 话题发布一条 std_msgs/String 消息。
运行：rosrun beginner_tutorials talker.py
"""
import rospy
from std_msgs.msg import String


def talker():
    # 1) 创建发布者：话题名 chatter，消息类型 String，队列长度 10
    pub = rospy.Publisher('chatter', String, queue_size=10)

    # 2) 初始化节点；anonymous=True 让节点重名时自动加后缀
    rospy.init_node('talker', anonymous=True)

    # 3) 10 Hz 的循环节拍
    rate = rospy.Rate(10)

    count = 0
    while not rospy.is_shutdown():
        count += 1
        hello_str = "hello world %s (第 %d 条)" % (rospy.get_time(), count)

        # loginfo 同时写：终端 + ~/.ros/log 日志文件 + /rosout 话题
        rospy.loginfo(hello_str)

        pub.publish(hello_str)
        rate.sleep()


if __name__ == '__main__':
    try:
        talker()
    except rospy.ROSInterruptException:
        pass
