from glob import glob

from setuptools import find_packages, setup

package_name = 'rover_base'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Zeel Patel',
    maintainer_email='z_patel3@u.pacific.edu',
    description='Base controller: differential-drive kinematics and wheel odometry.',
    license='TODO',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'base_controller = rover_base.base_controller:main',
        ],
    },
)
