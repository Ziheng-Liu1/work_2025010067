#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Week3 任务 1：两整数求和服务的客户端。

从命令行接收两个整数，等待服务可用后发送请求，并显示服务端返回的结果。
"""
import sys

import rospy

from beginner_tutorials.srv import AddTwoInts


def main():
    if len(sys.argv) != 3:
        print("用法: rosrun beginner_tutorials add_two_ints_client.py <a> <b>")
        sys.exit(1)

    a, b = int(sys.argv[1]), int(sys.argv[2])

    rospy.init_node("add_two_ints_client")
    # 等待服务可用，避免服务端还没起来就调用
    rospy.loginfo("等待服务 /add_two_ints 上线 ...")
    rospy.wait_for_service("/add_two_ints")

    try:
        add_two_ints = rospy.ServiceProxy("/add_two_ints", AddTwoInts)
        rospy.loginfo("客户端发出请求：a=%d, b=%d", a, b)
        resp = add_two_ints(a, b)
        rospy.loginfo("服务端返回：sum=%d", resp.sum)
    except rospy.ServiceException as exc:
        rospy.logerr("服务调用失败：%s", exc)


if __name__ == "__main__":
    main()
