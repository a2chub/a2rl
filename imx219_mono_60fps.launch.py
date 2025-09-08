#!/usr/bin/env python3

# SPDX-FileCopyrightText: NVIDIA CORPORATION & AFFILIATES
# Copyright (c) 2021-2024 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# SPDX-License-Identifier: Apache-2.0

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import ComposableNodeContainer, Node
from launch_ros.descriptions import ComposableNode


def generate_launch_description():
    """Generate launch description for IMX219 monochrome camera at 60fps."""
    pkg_dir = get_package_share_directory('isaac_ros_argus_camera')
    config_dir = os.path.join(pkg_dir, 'config', 'imx219')
    
    # Launch configuration
    namespace = LaunchConfiguration('namespace')
    camera_name = LaunchConfiguration('camera_name')
    camera_info_url = LaunchConfiguration('camera_info_url')
    use_gxf = LaunchConfiguration('use_gxf')
    use_nitros = LaunchConfiguration('use_nitros')
    
    # Declare launch arguments
    declare_namespace_cmd = DeclareLaunchArgument(
        'namespace', default_value='camera',
        description='Namespace for the camera node')
    
    declare_camera_name_cmd = DeclareLaunchArgument(
        'camera_name', default_value='imx219',
        description='Name of the camera')
    
    declare_camera_info_url_cmd = DeclareLaunchArgument(
        'camera_info_url', default_value='',
        description='URL to camera info file')
    
    declare_use_gxf_cmd = DeclareLaunchArgument(
        'use_gxf', default_value='true',
        description='Use GXF-based implementation')
    
    declare_use_nitros_cmd = DeclareLaunchArgument(
        'use_nitros', default_value='true',
        description='Use Nitros-based implementation')
    
    # GXF-based implementation
    gxf_container = ComposableNodeContainer(
        name='isaac_ros_argus_camera_container',
        namespace=namespace,
        package='rclcpp_components',
        executable='component_container',
        composable_node_descriptions=[
            ComposableNode(
                package='isaac_ros_argus_camera',
                plugin='nvidia::isaac_ros::argus::ArgusMonoNode',
                name='argus_camera',
                namespace=namespace,
                parameters=[{
                    'config_file': os.path.join(config_dir, 'imx219_mono_60fps.yaml'),
                    'camera_name': camera_name,
                    'camera_info_url': camera_info_url,
                }],
                remappings=[
                    ('image_raw', f'{camera_name}/image_raw'),
                    ('camera_info', f'{camera_name}/camera_info'),
                ]
            )
        ],
        output='screen',
        condition=IfCondition(use_gxf)
    )
    
    
    # Create the launch description and populate
    ld = LaunchDescription()
    
    # Declare the launch options
    ld.add_action(declare_namespace_cmd)
    ld.add_action(declare_camera_name_cmd)
    ld.add_action(declare_camera_info_url_cmd)
    ld.add_action(declare_use_gxf_cmd)
    ld.add_action(declare_use_nitros_cmd)
    
    # Add the actions to launch all of the camera nodes
    ld.add_action(gxf_container)
    
    return ld
