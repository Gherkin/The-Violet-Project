cmake_minimum_required(VERSION 3.10)

project(rme)

if(NOT CMAKE_BUILD_TYPE)
	set(CMAKE_BUILD_TYPE RelWithDebInfo)
endif()

set(CMAKE_CXX_FLAGS                "-Wall -Wextra -Wno-unused-parameter -Wno-unused-variable -Wno-deprecated-declarations -Wno-overloaded-virtual -Wno-strict-aliasing -Wno-sign-compare -Wno-unused-function -Wunused-result")
set(CMAKE_CXX_FLAGS_DEBUG          "-O0 -g -D__DEBUG__")
set(CMAKE_CXX_FLAGS_MINSIZEREL     "-Os -DNDEBUG")
set(CMAKE_CXX_FLAGS_RELEASE        "-O4 -DNDEBUG")
set(CMAKE_CXX_FLAGS_RELWITHDEBINFO "-O2 -g")

find_package(OpenGL REQUIRED)

if(APPLE)
    # Homebrew installs libarchive keg-only, under /usr/local on Intel
    # and /opt/homebrew on Apple Silicon.
    execute_process(COMMAND brew --prefix libarchive
        OUTPUT_VARIABLE LIBARCHIVE_BREW_PREFIX
        OUTPUT_STRIP_TRAILING_WHITESPACE
        ERROR_QUIET)
    if(LIBARCHIVE_BREW_PREFIX)
        list(APPEND CMAKE_PREFIX_PATH ${LIBARCHIVE_BREW_PREFIX})
    endif()
endif()
find_package(LibArchive REQUIRED)

# Boost.Thread is needed by json_spirit (BOOST_SPIRIT_THREADSAFE).
# Boost.System became header-only in 1.69 and its stub library is gone
# from recent releases, so do not ask for it.
if(WIN32)
    set(Boost_THREADAPI win32)
endif()
find_package(Boost 1.69.0 COMPONENTS thread REQUIRED)

find_package(wxWidgets COMPONENTS html aui gl adv core net base REQUIRED)

find_package(GLUT REQUIRED)
find_package(ZLIB REQUIRED)
find_package(Threads REQUIRED)

include(${wxWidgets_USE_FILE})
include(source/CMakeLists.txt)
add_executable(rme ${rme_H} ${rme_SRC})

set_target_properties(rme PROPERTIES CXX_STANDARD 17)
set_target_properties(rme PROPERTIES CXX_STANDARD_REQUIRED ON)

include_directories(${Boost_INCLUDE_DIRS} ${LibArchive_INCLUDE_DIRS} ${OPENGL_INCLUDE_DIR} ${GLUT_INCLUDE_DIRS} ${ZLIB_INCLUDE_DIR})
target_link_libraries(rme ${wxWidgets_LIBRARIES} ${Boost_LIBRARIES} ${LibArchive_LIBRARIES} ${OPENGL_LIBRARIES} ${GLUT_LIBRARIES} ${ZLIB_LIBRARIES} Threads::Threads)
