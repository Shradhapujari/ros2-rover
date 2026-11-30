cmake_minimum_required(VERSION 3.8)
project(rover_navigation)

find_package(ament_cmake REQUIRED)

install(
  DIRECTORY config launch maps
  DESTINATION share/${PROJECT_NAME}
)

if(BUILD_TESTING)
  # ruff lints the Python (docs/decisions.md), so no ament_flake8 or pep257.
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(test_slam_config test/test_slam_config.py TIMEOUT 120)
  # Starts slam.launch.py against a synthetic scan; needs the installed package.
  ament_add_pytest_test(test_slam_runs test/test_slam_runs.py TIMEOUT 180)
endif()

ament_package()
