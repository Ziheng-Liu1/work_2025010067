#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Week3 任务 2：把小乌龟的位姿转成 odom -> base_link 的动态 TF。

- 订阅 /turtle1/pose（turtlesim 给出的平面位姿 x, y, theta）
- 以第一帧的 (x, y) 作为平移原点，之后发布的都是相对原点的位移
- 时间戳取当前 ROS 时间（任务 2 用系统时间，故需 /use_sim_time=false）
"""
import math

import rospy
import tf2_ros
from geometry_msgs.msg import TransformStamped
from turtlesim.msg import Pose


class PoseToTf(object):
    def __init__(self):
        self.br = tf2_ros.TransformBroadcaster()
        self.origin = None            # 第一帧的 (x, y)，作为平移原点
        self.first_stamp = None
        self.sub = rospy.Subscriber("/turtle1/pose", Pose, self.pose_cb, queue_size=10)
        rospy.loginfo("pose_to_tf 启动：/turtle1/pose -> odom->base_link")

    def pose_cb(self, pose):
        # 第一帧确定平移原点
        if self.origin is None:
            self.origin = (pose.x, pose.y)
            rospy.loginfo("第一帧为原点：x0=%.3f y0=%.3f theta0=%.3f",
                          pose.x, pose.y, pose.theta)

        t = TransformStamped()
        t.header.stamp = rospy.Time.now()      # 当前 ROS 时间戳
        t.header.frame_id = "odom"             # 父坐标系
        t.child_frame_id = "base_link"         # 子坐标系

        # 平面运动：X、Y 平移 + 绕 Z 的偏航角
        t.transform.translation.x = pose.x - self.origin[0]
        t.transform.translation.y = pose.y - self.origin[1]
        t.transform.translation.z = 0.0

        # 偏航角 -> 四元数（只有绕 Z 的分量）
        yaw = pose.theta
        t.transform.rotation.x = 0.0
        t.transform.rotation.y = 0.0
        t.transform.rotation.z = math.sin(yaw / 2.0)
        t.transform.rotation.w = math.cos(yaw / 2.0)

        self.br.sendTransform(t)


def main():
    rospy.init_node("pose_to_tf")
    rospy.loginfo("use_sim_time = %s", rospy.get_param("/use_sim_time", False))
    PoseToTf()
    rospy.spin()


if __name__ == "__main__":
    main()
