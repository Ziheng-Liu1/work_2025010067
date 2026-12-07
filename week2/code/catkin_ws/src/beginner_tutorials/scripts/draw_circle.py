#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
beginner_tutorials/scripts/draw_circle.py
Week2 任务 5.3：用 Python 程序控制小乌龟画圆
向 /turtle1/cmd_vel 以 10 Hz 周期发送 geometry_msgs/Twist，
linear.x = 1.0（前进），angular.z = 1.0（左转），合成为半径 r = v/ω = 1 m 的圆。
运行：rosrun beginner_tutorials draw_circle.py
"""
import rospy
from geometry_msgs.msg import Twist


def draw_circle():
    rospy.init_node('draw_circle', anonymous=True)

    pub = rospy.Publisher('/turtle1/cmd_vel', Twist, queue_size=10)
    rate = rospy.Rate(10)  # 10 Hz

    vel = Twist()
    vel.linear.x = 1.0     # 前进速度 m/s
    vel.linear.y = 0.0
    vel.linear.z = 0.0
    vel.angular.x = 0.0
    vel.angular.y = 0.0
    vel.angular.z = 1.0    # 转向角速度 rad/s

    rospy.loginfo('开始画圆：linear.x=%.1f m/s, angular.z=%.1f rad/s, 半径=%.1f m',
                  vel.linear.x, vel.angular.z, vel.linear.x / vel.angular.z)

    while not rospy.is_shutdown():
        pub.publish(vel)
        rate.sleep()


if __name__ == '__main__':
    try:
        draw_circle()
    except rospy.ROSInterruptException:
        pass
