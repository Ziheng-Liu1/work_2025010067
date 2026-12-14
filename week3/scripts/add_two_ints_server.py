#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Week3 任务 1：两整数求和服务的服务端。

收到请求后计算 a+b，把和作为响应返回；服务端保持运行，可连续接收请求。
"""
import rospy

from beginner_tutorials.srv import AddTwoInts, AddTwoIntsResponse


def handle_add_two_ints(req):
    """服务回调：只在服务端执行真正的加法，客户端不参与计算。"""
    result = req.a + req.b
    rospy.loginfo("收到请求 a=%d, b=%d  ->  计算结果 sum=%d", req.a, req.b, result)
    return AddTwoIntsResponse(result)


def main():
    rospy.init_node("add_two_ints_server")
    # 服务名 /add_two_ints，服务类型 beginner_tutorials/AddTwoInts
    rospy.Service("/add_two_ints", AddTwoInts, handle_add_two_ints)
    rospy.loginfo("服务端已就绪，等待 /add_two_ints 请求 ...")
    rospy.spin()  # 保持运行，继续接收请求


if __name__ == "__main__":
    main()
