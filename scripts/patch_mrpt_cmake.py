#!/usr/bin/env python3
"""
Add CMAKE_C_FLAGS to every mrpt_lib* ExternalProject_Add that's missing it.
Inserts the flag line immediately after the -DCMAKE_BUILD_TYPE line.
"""
import os, re, glob

TARGET = '-DCMAKE_BUILD_TYPE=${CMAKE_BUILD_TYPE}'
INSERT = ('    # Ubuntu 24.04 / GCC 13: freeglut 3rdparty needs _GNU_SOURCE for usleep/strdup\n'
          '    "-DCMAKE_C_FLAGS=-D_GNU_SOURCE -Wno-error=implicit-function-declaration"')

cmake_files = glob.glob('/home/ros/mola/src/mrpt_ros/*/CMakeLists.txt')

for path in sorted(cmake_files):
    content = open(path).read()
    if 'ExternalProject_Add' not in content:
        continue
    if 'CMAKE_C_FLAGS' in content:
        print(f'Already patched: {path}')
        continue
    if TARGET not in content:
        print(f'WARNING: target string not found in {path}')
        continue
    new_content = content.replace(TARGET, TARGET + '\n' + INSERT, 1)
    open(path, 'w').write(new_content)
    print(f'Patched: {path}')

print('Done.')
