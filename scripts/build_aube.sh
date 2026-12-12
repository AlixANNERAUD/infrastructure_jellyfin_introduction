#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/H
"${CXX:-g++}" -std=c++17 -Ofast -march=native -ffp-contract=fast -fopenmp -Wall -Ibuild/headers/usr/include scripts/aube.cpp -o build/H/aube ${EMBREE_LIBS:--lembree4}
