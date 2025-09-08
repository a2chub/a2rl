from setuptools import find_packages, setup

package_name = 'imx219_camera_node'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='nonsaya',
    maintainer_email='nonsaya@todo.todo',
    description='TODO: Package description',
    license='TODO: License declaration',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'imx219_camera_publisher = imx219_camera_node.imx219_camera_publisher:main',
            'imx219_mono_publisher = imx219_camera_node.imx219_mono_publisher:main',
            'simple_camera_publisher = imx219_camera_node.simple_camera_publisher:main',
            'optimized_camera_publisher = imx219_camera_node.optimized_camera_publisher:main',
            'basic_camera_publisher = imx219_camera_node.basic_camera_publisher:main',
            'v4l2_camera_publisher = imx219_camera_node.v4l2_camera_publisher:main',
            'image_viewer = imx219_camera_node.image_viewer:main',
        ],
    },
)
