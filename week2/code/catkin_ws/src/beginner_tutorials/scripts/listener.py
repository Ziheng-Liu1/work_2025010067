#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
beginner_tutorials/scripts/listener.py
Week2 任务 4.4：订阅者 Subscriber
订阅 /chatter，收到消息后打印 "I heard: [...]"。
运行：rosrun beginner_tutorials listener.py
"""
import rospy
from std_msgs.msg import String


def callback(data):
    # anonymous=True 时节点名带后缀，get_caller_id() 让两个 listener 的输出可区分
    rospy.loginfo(rospy.get_caller_id() + 'I heard: [%s]', data.data)


def listener():
    # anonymous=True：同一脚本可以再开第二个 listener 而不会顶掉第一个
    rospy.init_node('listener', anonymous=True)

    # queue_size 不写时默认 None（无限缓冲），消息堆积会吃内存
    rospy.Subscriber('chatter', String, callback)

    # 阻塞，直到 Ctrl+C
    rospy.spin()


if __name__ == '__main__':
    listener()
