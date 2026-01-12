AFL_CC ?= afl-clang-fast
AFL_CXX ?= afl-clang-fast++

CC = clang
CXX = clang++

CFLAGS  ?= -O2 -fno-omit-frame-pointer -g 
LDFLAGS ?=
RUNTIME_OBJ ?= /usr/local/lib/afl/afl-compiler-rt.o

# Disable user-space instrumentation, we update the bitmap manually from KCOV
# AFL_ENV = AFL_LLVM_INSTRUMENT=NONE
AFL_ENV = 

all: kcov_afl_bridge

kcov_afl_bridge: kcov_afl_bridge.o target.o 
	AFL_MAP_SIZE=16777216 AFL_LLVM_INSTRUMENT=NONE $(AFL_ENV) $(AFL_CXX) $(CFLAGS) $^ -o $@ $(LDFLAGS)

kcov_afl_bridge.o: kcov_afl_bridge.cpp fuzz.h 
	AFL_MAP_SIZE=16777216 AFL_LLVM_INSTRUMENT=NONE $(AFL_CXX) $(CFLAGS) -c $< -o $@

# afl_entry.o: afl_entry.c
# 	AFL_LLVM_INSTRUMENT=NONE $(AFL_CC) $(CFLAGS) -c $< -o $@

target.o: target.cpp fuzz.h
	AFL_MAP_SIZE=16777216 AFL_LLVM_INSTRUMENT=NONE $(AFL_CXX) $(CFLAGS) -c $< -o $@

clean:
	rm -f kcov_afl_bridge *.o

libfuzzer_fuzz: libfuzzer_target.o libfuzzer_entrypoint.o
	$(CXX)  $^ -o $@ -fsanitize=fuzzer

libfuzzer_target.o: target.cpp fuzz.h
	$(CXX) $(CFLAGS) -c $< -o $@ -fsanitize=fuzzer-no-link

libfuzzer_entrypoint.o: libfuzzer_entrypoint.c fuzz.h
	$(CXX) $(CFLAGS) -c $< -o $@ -fsanitize=fuzzer-no-link

.PHONY: all clean