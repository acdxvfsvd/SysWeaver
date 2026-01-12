#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/signalfd.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/types.h>
#include <sys/xattr.h>
#include <sys/vfs.h>
#include <sys/uio.h>
#include <sys/time.h>
#include <unistd.h>

#include <linux/loop.h>
#include <linux/fs.h>
#include <linux/fscrypt.h>
#include <linux/fsverity.h>
#include <linux/fsmap.h>
#include <linux/falloc.h>

#include <string>
#include <vector>
#include <set>
#include <algorithm>

#include "fuzz.h"

using std::string;
using std::vector;

std::set<uint64_t> kcov_pcs;
#define KCOV_PC_OUTPUT_FILE "/dev/shm/kcov_pcs.txt"

void fail_kfuzz(const char *msg, ...) {
    int e = errno;
    va_list args;
    va_start(args, msg);
    vfprintf(stderr, msg, args);
    va_end(args);
    fprintf(stderr, " (errno %d)\n", e);
    _exit(1);
}

// kcov tracking
__attribute__((section("__libfuzzer_extra_counters"))) unsigned char
    libfuzzer_coverage_kfuzz[32 << 10];
uint64_t *kcov_data_kfuzz = NULL;
#define KCOV_COVER_SIZE (256 << 16)
#define KCOV_TRACE_PC 0
#define KCOV_INIT_TRACE64 _IOR('c', 1, uint64_t)
#define KCOV_ENABLE _IO('c', 100)

int fuzz_last_seed_fd_kfuzz = -1;
#define LAST_SEED_FILE_PATH "/root/last_seed"

extern "C" void register_device(); // implementation in the harness

extern "C" size_t LLVMFuzzerInitialize(int *argc, char ***argv) {
    int kcov = open("/sys/kernel/debug/kcov", O_RDWR);
    if (kcov == -1) fail_kfuzz("open of /sys/kernel/debug/kcov failed");
    if (ioctl(kcov, KCOV_INIT_TRACE64, KCOV_COVER_SIZE)) fail_kfuzz("ioctl init kcov failed");
    kcov_data_kfuzz = (uint64_t *)mmap(NULL, KCOV_COVER_SIZE * sizeof(kcov_data_kfuzz[0]), PROT_READ|PROT_WRITE, MAP_SHARED, kcov, 0);
    if (kcov_data_kfuzz == MAP_FAILED) fail_kfuzz("mmap of kcov failed");
    if (ioctl(kcov, KCOV_ENABLE, KCOV_TRACE_PC)) fail_kfuzz("ioctl enable kcov failed");
    close(kcov);
    fuzz_last_seed_fd_kfuzz = open(LAST_SEED_FILE_PATH, O_RDWR | O_CREAT, 0666);
    if (fuzz_last_seed_fd_kfuzz == -1) fail_kfuzz("open of " LAST_SEED_FILE_PATH " failed");
    FILE *kcov_pcs_file = fopen(KCOV_PC_OUTPUT_FILE, "w");
    if (kcov_pcs_file == NULL) fail_kfuzz("open of " KCOV_PC_OUTPUT_FILE " failed");
    fclose(kcov_pcs_file);

    signal(SIGPIPE, SIG_IGN);
    register_device();

    return 0;
}

static void kcov_start() {
    __atomic_store_n(&kcov_data_kfuzz[0], 0, __ATOMIC_RELAXED);
}
static void kcov_stop() {
    uint64_t ncov = __atomic_load_n(&kcov_data_kfuzz[0], __ATOMIC_RELAXED);
    if (ncov >= KCOV_COVER_SIZE) fail_kfuzz("too much coverage: %llu", (unsigned long long)ncov);
    int kcov_pcs_size = kcov_pcs.size();
    for (uint64_t i=0; i<ncov; i++) {
        uint64_t pc = __atomic_load_n(&kcov_data_kfuzz[i+1], __ATOMIC_RELAXED);
        libfuzzer_coverage_kfuzz[pc % sizeof(libfuzzer_coverage_kfuzz)]++;
        kcov_pcs.insert(pc);
    }
    if (kcov_pcs.size() > (size_t)kcov_pcs_size) {
        FILE *kcov_pcs_file = fopen(KCOV_PC_OUTPUT_FILE, "w");
        if (kcov_pcs_file == NULL) fail_kfuzz("open of " KCOV_PC_OUTPUT_FILE " failed");
        for (auto pc : kcov_pcs) {
            fprintf(kcov_pcs_file, "%llx\n", (unsigned long long)pc);
        }
        fclose(kcov_pcs_file);
    }
}

extern "C" size_t LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
    kcov_start();
    
    uint8_t *input = (uint8_t *)data;
    Fuzz(input, size);

    kcov_stop();
    return 0;
}