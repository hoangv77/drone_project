# Require a reasonably modern CMake version. ROS 2 Humble supports this version.
cmake_minimum_required(VERSION 3.8)

# Define the package/project name. This must match the name in package.xml.
project(px4_interface_node)

set(PX4_COMPATIBILITY_PROFILE "modern_px4" CACHE STRING "PX4 firmware contract")
set_property(CACHE PX4_COMPATIBILITY_PROFILE PROPERTY STRINGS modern_px4 legacy_1_14_passive h743_v2_px4_1_18_passive nxt_dual_px4_1_18_passive)
set(PX4_H743_PASSIVE 0)
set(PX4_NXT_DUAL_PASSIVE 0)
if(PX4_COMPATIBILITY_PROFILE STREQUAL "legacy_1_14_passive")
  set(PX4_LEGACY_1_14_PASSIVE 1)
elseif(PX4_COMPATIBILITY_PROFILE STREQUAL "modern_px4")
  set(PX4_LEGACY_1_14_PASSIVE 0)
elseif(PX4_COMPATIBILITY_PROFILE STREQUAL "h743_v2_px4_1_18_passive")
  set(PX4_LEGACY_1_14_PASSIVE 0)
  set(PX4_H743_PASSIVE 1)
elseif(PX4_COMPATIBILITY_PROFILE STREQUAL "nxt_dual_px4_1_18_passive")
  set(PX4_LEGACY_1_14_PASSIVE 0)
  set(PX4_NXT_DUAL_PASSIVE 1)
else()
  message(FATAL_ERROR "Unknown PX4_COMPATIBILITY_PROFILE: ${PX4_COMPATIBILITY_PROFILE}")
endif()
configure_file(src/compatibility.hpp.in generated/compatibility.hpp @ONLY)
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/compatibility_profile" "${PX4_COMPATIBILITY_PROFILE}\n")
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/compatibility_profile" DESTINATION share/${PROJECT_NAME})

# Enable useful compiler warnings when compiling with GCC or Clang.
# Warnings help us catch suspicious C++ without preventing the build.
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# Locate the ROS 2 build system and every package used by our code.
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rcl_interfaces REQUIRED)
find_package(px4_msgs REQUIRED)
if(PX4_LEGACY_1_14_PASSIVE OR PX4_H743_PASSIVE OR PX4_NXT_DUAL_PASSIVE)
  # Direct passive colcon builds must enforce the same message pin as deployment.
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  execute_process(COMMAND "${Python3_EXECUTABLE}"
    "${CMAKE_CURRENT_SOURCE_DIR}/../../deployment/cm5/schema.py" check-message-schemas
    "${px4_msgs_DIR}/.." --profile "${PX4_COMPATIBILITY_PROFILE}"
    RESULT_VARIABLE schema_result ERROR_VARIABLE schema_error)
  if(NOT schema_result EQUAL 0)
    message(FATAL_ERROR "Passive PX4 message contract rejected: ${schema_error}")
  endif()
endif()
find_package(builtin_interfaces REQUIRED)

# Locate ROS's message-generation and C++ type-support packages.
find_package(rosidl_default_generators REQUIRED)
find_package(rosidl_typesupport_cpp REQUIRED)

# Generate the clean telemetry message and flight-mode service.
#
# DEPENDENCIES lists message packages referenced inside DroneState.msg.
# We need builtin_interfaces because the message contains
# builtin_interfaces/Time last_update_time.
rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/DroneState.msg"
  "msg/CommandContext.msg"
  "srv/SetFlightMode.srv"
  "srv/ExecuteCommand.srv"
  DEPENDENCIES builtin_interfaces
)

# Compile src/px4_interface_node.cpp into an executable named
# px4_interface_node.
add_executable(px4_interface_node_executable
  src/px4_interface_node.cpp
)

set_target_properties(px4_interface_node_executable PROPERTIES
  OUTPUT_NAME px4_interface_node
)
target_compile_features(px4_interface_node_executable PUBLIC cxx_std_17)
target_include_directories(px4_interface_node_executable PRIVATE "${CMAKE_CURRENT_BINARY_DIR}/generated")

# Link the ordinary ROS 2 dependencies used by the C++ source file.
ament_target_dependencies(px4_interface_node_executable
  rclcpp
  rcl_interfaces
  px4_msgs
  builtin_interfaces
)

# Obtain the C++ type-support target generated for our interfaces.
# This is necessary because the executable and custom message live in the
# same package.
rosidl_get_typesupport_target(cpp_typesupport_target
  ${PROJECT_NAME}
  "rosidl_typesupport_cpp"
)

# Link the executable to the generated message and service C++ type support.
target_link_libraries(px4_interface_node_executable
  "${cpp_typesupport_target}"
)

# Install the executable where `ros2 run` expects ROS 2 executables.
# After building, it can be launched with:
#   ros2 run px4_interface_node px4_interface_node
install(TARGETS
  px4_interface_node_executable
  DESTINATION lib/${PROJECT_NAME}
)

# Tell packages that depend on us that our generated interfaces need the
# ROS interface runtime.
ament_export_dependencies(rosidl_default_runtime)

if(BUILD_TESTING)
  find_package(launch_testing_ament_cmake REQUIRED)
  if(PX4_LEGACY_1_14_PASSIVE)
    add_launch_test(test/test_legacy_telemetry.py TIMEOUT 90)
  elseif(PX4_H743_PASSIVE OR PX4_NXT_DUAL_PASSIVE)
    add_launch_test(test/test_h743_telemetry.py TIMEOUT 90)
  else()
    add_launch_test(test/test_flight_mode.py TIMEOUT 120)
  endif()
endif()

# Finish configuring this as an ament package.
# Keep this as the final command in the file.
ament_package()
