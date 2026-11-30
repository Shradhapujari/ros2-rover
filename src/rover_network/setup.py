from setuptools import find_packages, setup

package_name = 'rover_network'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Mayuresh More',
    maintainer_email='m_more1@u.pacific.edu',
    description='Network tools for the rover: round-trip latency and loss tests over DDS.',
    license='TODO',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'rtt_echo = rover_network.rtt_echo:main',
            'rtt_probe = rover_network.rtt_probe:main',
        ],
    },
)
