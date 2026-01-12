// kcov_afl_bridge.c
#define _GNU_SOURCE
#include <fcntl.h>
#include <inttypes.h>
#include <pthread.h>
#include <signal.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#include <set>

#include "fuzz.h"


std::set<uint64_t> kcov_pcs;
#define KCOV_PC_OUTPUT_FILE "/dev/shm/kcov_pcs.txt"
int kcov_pcs_size = 0;

/* ---- AFL++ runtime (no headers needed) ---- */
extern "C" void __afl_coverage_interesting(unsigned char val, unsigned int id);

// extern "C" void save_afl_coverage(uint32_t idx);

// extern "C"  {
// extern unsigned char* __afl_area_ptr;
// }
// extern "C" unsigned int __afl_area_size;

/* ---- KCOV UAPI (subset) ----
 * from include/uapi/linux/kcov.h
 */
#ifndef KCOV_INIT_TRACE64
# define KCOV_INIT_TRACE64   _IOR('c', 1, uint64_t)
# define KCOV_DISABLE      _IO('c', 101)
# define KCOV_ENABLE       _IO('c', 100)
# define KCOV_TRACE_PC     0
# define KCOV_TRACE_CMP    1
#endif

/* ---- Tunables ---- */
#define KCOV_BUF_ENTRIES   (16777216)  /* number of 64-bit PCs to record */
#define AFL_MAP_SIZE       (16777216)     /* default; keep consistent with afl-fuzz */

unsigned char local_bitmap[AFL_MAP_SIZE];

extern "C" void register_device(); // implementation in the harness

/* KCOV shared memory (first u64 = count, then count PCs) */
static volatile uint64_t *kcov_area;
static int kcov_fd = -1;

/* A simple 64-bit mix (splitmix64) to hash PCs to bitmap indices */
static inline uint64_t mix64(uint64_t x) {
  x += 0x9e3779b97f4a7c15ULL;
  x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
  x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
  return x ^ (x >> 31);
}

/* Feed a sequence of PCs to AFL bitmap as *edges* using a rolling prev hash */
static void feed_to_afl_from_pcs(const uint64_t *pcs, size_t n) {
  // uint32_t prev = 0;
  for (size_t i = 0; i < n; i++) {
    uint64_t pc = pcs[i];
    uint32_t idx = pc % AFL_MAP_SIZE;
    // local_bitmap[idx]++;
    // fprintf(stderr, "[AFL] n: %zu, idx: %u\n", n, idx);
    __afl_coverage_interesting(1, idx);                           /* saturating-like is fine */
    // __afl_area_ptr[idx]++;
    // prev = cur;
    kcov_pcs.insert(pc);
  }
  
  if (kcov_pcs.size() > kcov_pcs_size) {
    FILE *kcov_pcs_file = fopen(KCOV_PC_OUTPUT_FILE, "w");
    if (kcov_pcs_file == NULL) { perror("open of " KCOV_PC_OUTPUT_FILE " failed"); exit(1); }
    for (auto pc : kcov_pcs) {
      fprintf(kcov_pcs_file, "%llx\n", (unsigned long long)pc);
    }
    fclose(kcov_pcs_file);
    kcov_pcs_size = kcov_pcs.size();
  }
}

/* Minimal KCOV setup for current thread */
static void kcov_init(void) {
  kcov_fd = open("/sys/kernel/debug/kcov", O_RDWR);
  if (kcov_fd < 0) { perror("open(/sys/kernel/debug/kcov)"); exit(1); }

  /* Allocate KCOV buffer (N u64 entries) */
  if (ioctl(kcov_fd, KCOV_INIT_TRACE64, KCOV_BUF_ENTRIES)) {
    perror("ioctl(KCOV_INIT_TRACE64)");
    exit(1);
  }

  size_t mmap_size = KCOV_BUF_ENTRIES * sizeof(uint64_t);
  kcov_area = (volatile uint64_t *)mmap(NULL, mmap_size, PROT_READ | PROT_WRITE,
                                        MAP_SHARED, kcov_fd, 0);
  if (kcov_area == MAP_FAILED) { perror("mmap(kcov)"); exit(1); }
  if (ioctl(kcov_fd, KCOV_ENABLE, KCOV_TRACE_PC)) {
    perror("ioctl(KCOV_ENABLE, KCOV_TRACE_PC)");
    exit(1);
  }
  // load the previous pcs from the file
  FILE *kcov_pcs_file = fopen(KCOV_PC_OUTPUT_FILE, "r");
  if (kcov_pcs_file == NULL) { kcov_pcs_size = 0; kcov_pcs.clear(); return; }
  uint64_t pc;
  while (fscanf(kcov_pcs_file, "%lx\n", &pc) != EOF) {
    kcov_pcs.insert(pc);
  }
  fclose(kcov_pcs_file);
}

/* Enable/disable KCOV around each testcase */
static inline void kcov_enable(void) {
  /* reset counter before use */
  __atomic_store_n(&kcov_area[0], 0, __ATOMIC_RELAXED);
  
  memset(local_bitmap, 0, sizeof(local_bitmap));
}
static inline void kcov_disable(void) {
  if (ioctl(kcov_fd, KCOV_DISABLE, 0)) {
    perror("ioctl(KCOV_DISABLE)");
    exit(1);
  }
}

__AFL_FUZZ_INIT();

int main(int argc, char **argv) {



#ifdef __AFL_HAVE_MANUAL_CONTROL
__AFL_INIT();
#endif

  /* Attach to AFL shm and start its forkserver/persistent plumbing */
  register_device();
  kcov_init();
  

  /* Setup KCOV once for this thread */
  unsigned char *buf = __AFL_FUZZ_TESTCASE_BUF;

  /* Persistent loop: AFL will feed many testcases per process */
  while (__AFL_LOOP(10000)) {
    int len = __AFL_FUZZ_TESTCASE_LEN;
    /* If you prefer stdin, read here; or keep the @@ file approach above */
    kcov_enable();
    // fprintf(stderr, "[AFL] first 8 bytes: ");
    // for (int i = 0; i < 8; i++) {
    //   fprintf(stderr, "%02x ", buf[i]);
    // }
    // fprintf(stderr, "\n");
    // fprintf(stderr, "[AFL] len: %d\n", len);
    Fuzz(buf, len);
    

    /* Pull PCs from KCOV area and update AFL map */
    uint64_t count = __atomic_load_n(&kcov_area[0], __ATOMIC_RELAXED);
    // fprintf(stderr, "[AFL] count: %lu\n", count);
    if (count > 0 && count < KCOV_BUF_ENTRIES) {
      feed_to_afl_from_pcs((const uint64_t *)&kcov_area[1], (size_t)count);
    }
    /* AFL reads the bitmap after we return to the fuzzer loop */
  }

  kcov_disable();

  return 0;
}
