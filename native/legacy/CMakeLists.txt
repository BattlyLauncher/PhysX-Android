cmake_minimum_required(VERSION 3.22)
project(LegacyPhysX LANGUAGES C CXX)

if(NOT ANDROID OR NOT ANDROID_ABI STREQUAL "arm64-v8a")
    message(FATAL_ERROR "Use the NDK toolchain for arm64-v8a")
endif()
set(PHYSX_ROOT_DIR "${SDK}/physx")
set(PXSHARED_PATH "${SDK}/pxshared")
set(CMAKEMODULES_PATH "${SDK}/externals/cmakemodules")
set(CMAKEMODULES_VERSION local)
set(TARGET_BUILD_PLATFORM android)
set(PX_GENERATE_STATIC_LIBRARIES ON CACHE BOOL "" FORCE)
set(NV_USE_GAMEWORKS_OUTPUT_DIRS OFF CACHE BOOL "" FORCE)
set(CMAKE_CXX_VISIBILITY_PRESET hidden)
set(CMAKE_VISIBILITY_INLINES_HIDDEN ON)
# The 4.1 Android preset treats warnings from modern clang as errors.
add_compile_options("-ffile-prefix-map=${SDK}=PhysX4" "-ffile-prefix-map=${CMAKE_ANDROID_NDK}=ndk"
    -Wno-error -Wno-unknown-warning-option -Wno-deprecated-declarations
    -Wno-unused-command-line-argument -fno-strict-aliasing -g0)
add_subdirectory("${PHYSX_ROOT_DIR}/source/compiler/cmake" sdk)

add_library(bindings SHARED "${PHYSX_ROOT_DIR}/source/physxjnibindings/src/PhysXJni.cpp")
set_target_properties(bindings PROPERTIES OUTPUT_NAME "physx_jni_${VERSION_ID}")
target_compile_options(bindings PRIVATE -fno-exceptions -fno-rtti)
target_compile_definitions(bindings PRIVATE PX_JNIBINDINGS PX_SUPPORT_PVD=0 PX_PHYSX_STATIC_LIB)
target_include_directories(bindings PRIVATE "${PHYSX_ROOT_DIR}/include" "${PXSHARED_PATH}/include"
    "${PHYSX_ROOT_DIR}/source/common/include" "${PHYSX_ROOT_DIR}/source/common/src")
target_link_options(bindings PRIVATE -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384
    -Wl,--exclude-libs,ALL -Wl,--gc-sections -Wl,--no-undefined)
target_link_libraries(bindings PRIVATE -Wl,--start-group PhysXExtensions PhysXVehicle
    PhysXCharacterKinematic PhysXCooking PhysX PhysXPvdSDK PhysXCommon PhysXFoundation
    -Wl,--end-group log android)
