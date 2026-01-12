# HARNESS_TEMPLATE = """
#     ```c
#     #define _GNU_SOURCE
#     #include <dirent.h>
#     #include <errno.h>
#     #include <fcntl.h>
#     #include <signal.h>
#     #include <stdarg.h>
#     #include <stdio.h>
#     #include <stdlib.h>
#     #include <string.h>
#     #include <sys/ioctl.h>
#     #include <sys/mman.h>
#     #include <sys/mount.h>
#     #include <sys/signalfd.h>
#     #include <sys/stat.h>
#     #include <unistd.h>

#     #include <set>

#     std::set<uint64_t> kcov_pcs;
#     #define KCOV_PC_OUTPUT_FILE "/dev/shm/kcov_pcs.txt"

#     void fail_kfuzz(const char *msg, ...) {
#         int e = errno;
#         va_list args;
#         va_start(args, msg);
#         vfprintf(stderr, msg, args);
#         va_end(args);
#         fprintf(stderr, " (errno %d)\n", e);
#         _exit(1);
#     }

#     // kcov tracking
#     __attribute__((section("__libfuzzer_extra_counters"))) unsigned char
#         libfuzzer_coverage_kfuzz[32 << 10];
#     uint64_t *kcov_data_kfuzz = NULL;
#     #define KCOV_COVER_SIZE (256 << 10)
#     #define KCOV_TRACE_PC 0
#     #define KCOV_INIT_TRACE64 _IOR('c', 1, uint64_t)
#     #define KCOV_ENABLE _IO('c', 100)

#     int fuzz_last_seed_fd_kfuzz = -1;
#     #define LAST_SEED_FILE_PATH "/root/last_seed"

#     extern "C" size_t LLVMFuzzerInitialize(int *argc, char ***argv) {
#         int kcov = open("/sys/kernel/debug/kcov", O_RDWR);
#         if (kcov == -1) fail_kfuzz("open of /sys/kernel/debug/kcov failed");
#         if (ioctl(kcov, KCOV_INIT_TRACE64, KCOV_COVER_SIZE)) fail_kfuzz("ioctl init kcov failed");
#         kcov_data_kfuzz = (uint64_t *)mmap(NULL, KCOV_COVER_SIZE * sizeof(kcov_data_kfuzz[0]), PROT_READ|PROT_WRITE, MAP_SHARED, kcov, 0);
#         if (kcov_data_kfuzz == MAP_FAILED) fail_kfuzz("mmap of kcov failed");
#         if (ioctl(kcov, KCOV_ENABLE, KCOV_TRACE_PC)) fail_kfuzz("ioctl enable kcov failed");
#         close(kcov);
#         fuzz_last_seed_fd_kfuzz = open(LAST_SEED_FILE_PATH, O_RDWR | O_CREAT, 0666);
#         if (fuzz_last_seed_fd_kfuzz == -1) fail_kfuzz("open of " LAST_SEED_FILE_PATH " failed");
#         FILE *kcov_pcs_file = fopen(KCOV_PC_OUTPUT_FILE, "w");
#         if (kcov_pcs_file == NULL) fail_kfuzz("open of " KCOV_PC_OUTPUT_FILE " failed");
#         fclose(kcov_pcs_file);
#         return 0;
#     }

#     static void kcov_start() {
#         __atomic_store_n(&kcov_data_kfuzz[0], 0, __ATOMIC_RELAXED);
#     }
#     static void kcov_stop() {
#         uint64_t ncov = __atomic_load_n(&kcov_data_kfuzz[0], __ATOMIC_RELAXED);
#         if (ncov >= KCOV_COVER_SIZE) fail_kfuzz("too much coverage: %llu", ncov);
#         int kcov_pcs_size = kcov_pcs.size();
#         for (uint64_t i=0; i<ncov; i++) {
#             uint64_t pc = __atomic_load_n(&kcov_data_kfuzz[i+1], __ATOMIC_RELAXED);
#             libfuzzer_coverage_kfuzz[pc % sizeof(libfuzzer_coverage_kfuzz)]++;
#             kcov_pcs.insert(pc);
#         }
#         if (kcov_pcs.size() > kcov_pcs_size) {
#             FILE *kcov_pcs_file = fopen(KCOV_PC_OUTPUT_FILE, "w");
#             if (kcov_pcs_file == NULL) fail_kfuzz("open of " KCOV_PC_OUTPUT_FILE " failed");
#             for (auto pc : kcov_pcs) {
#                 fprintf(kcov_pcs_file, "%llx\n", pc);
#             }
#             fclose(kcov_pcs_file);    
#         }
#     }
   


#     extern "C" size_t LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
#         // Save seed
#         ftruncate(fuzz_last_seed_fd_kfuzz, 0);
#         lseek(fuzz_last_seed_fd_kfuzz, 0, SEEK_SET);
#         write(fuzz_last_seed_fd_kfuzz, data, size);
#         fsync(fuzz_last_seed_fd_kfuzz);
#         kcov_start();

#         // Do the actual things here. 
        
#         kcov_stop();
#         return 0;
#     }
#     ```
# """


HARNESS_TEMPLATE = r"""
```c
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#include "nyx_api.h"

kAFL_payload *kafl_agent_init(bool verbose)
{
	host_config_t host_config = { 0 };

	hprintf("Initialize kAFL agent\n");
	// set ready state
	kAFL_hypercall(HYPERCALL_KAFL_ACQUIRE, 0);
	kAFL_hypercall(HYPERCALL_KAFL_RELEASE, 0);

	// filters
	kAFL_hypercall(HYPERCALL_KAFL_SUBMIT_CR3, 0);
	kAFL_hypercall(HYPERCALL_KAFL_USER_SUBMIT_MODE, KAFL_MODE_64);

	kAFL_hypercall(HYPERCALL_KAFL_GET_HOST_CONFIG, (uintptr_t)&host_config);

	if (verbose) {
		hprintf("GET_HOST_CONFIG\n");
		hprintf("\thost magic:  0x%x, version: 0x%x\n",
		        host_config.host_magic,
		        host_config.host_version);
		hprintf("\tbitmap size: 0x%x, ijon:    0x%x\n",
		        host_config.bitmap_size,
		        host_config.ijon_bitmap_size);
		hprintf("\tpayload size: %u KB\n", host_config.payload_buffer_size / 1024);
		hprintf("\tworker id: %d\n", host_config.worker_id);
	}

	if (host_config.host_magic != NYX_HOST_MAGIC) {
		hprintf("HOST_MAGIC mismatch: %08x != %08x\n", host_config.host_magic, NYX_HOST_MAGIC);
		habort("HOST_MAGIC mismatch!");
	}

	if (host_config.host_version != NYX_HOST_VERSION) {
		hprintf("HOST_VERSION mismatch: %08x != %08x\n",
		        host_config.host_version,
		        NYX_HOST_VERSION);
		habort("HOST_VERSION mismatch!");
	}

	agent_config_t agent_config = { 0 };
	agent_config.agent_magic = NYX_AGENT_MAGIC;
	agent_config.agent_version = NYX_AGENT_VERSION;
	//agent_config.agent_timeout_detection = 0; // timeout by host
	//agent_config.agent_tracing = 0; // trace by host
	//agent_config.agent_ijon_tracing = 0; // no IJON
	agent_config.agent_non_reload_mode = 0; // no persistent mode
	//agent_config.trace_buffer_vaddr = 0xdeadbeef;
	//agent_config.ijon_trace_buffer_vaddr = 0xdeadbeef;
	agent_config.coverage_bitmap_size = host_config.bitmap_size;
	//agent_config.input_buffer_size;
	//agent_config.dump_payloads; // set by hypervisor (??)

	kAFL_hypercall(HYPERCALL_KAFL_SET_AGENT_CONFIG, (uintptr_t)&agent_config);

	kAFL_payload *payload_buffer =
	    (kAFL_payload *)aligned_alloc((size_t)sysconf(_SC_PAGESIZE), host_config.payload_buffer_size);
	if (!payload_buffer) {
		habort("failed to allocate payload buffer !\n");
	}

	// ensure in resident memory
	mlock(payload_buffer, host_config.payload_buffer_size);
	// mmap shared buffer between QEMU and the fuzzer
	kAFL_hypercall(HYPERCALL_KAFL_GET_PAYLOAD, (uintptr_t)payload_buffer);

	uint64_t buffer[3] = { 0 };
    buffer[0] = 0xffffffff80000000; // low range
    buffer[1] = 0xffffffffa0000000; // high range
    buffer[2] = 0;     // IP filter index [0-3]
    kAFL_hypercall(HYPERCALL_KAFL_RANGE_SUBMIT, (uint64_t)buffer);

	return payload_buffer;
}



int Fuzz(uint8_t *data, size_t size) {
    // Do actual fuzzing here. 
    return 0;
}

int main() {
    kAFL_payload *payload_buffer = kafl_agent_init(false);

    // Do time consuming initialization here, like opening devices, etc.
    // This is done only once per session and will be captured by the snapshot.
    
    // Get the next payload from the hypervisor.
    kAFL_hypercall(HYPERCALL_KAFL_NEXT_PAYLOAD, 0);
    // Acquire the payload buffer.
    kAFL_hypercall(HYPERCALL_KAFL_ACQUIRE, 0);
    // Fuzz the payload.
    Fuzz(payload_buffer->data, payload_buffer->size);
    // Release the payload buffer.
    kAFL_hypercall(HYPERCALL_KAFL_RELEASE, 0);

    return 0;
}
```

"""

FUZZ_H_PROMPT = """
- Include a `fuzz.h` header file which already exists in the output directory. It contains the following auxiliary functions:
    - `void fi_init(FuzzInput *fi, const uint8_t *data, size_t size)` - Initialize the fuzz input from the raw fuzzer buffer
	- `size_t fi_remaining(const FuzzInput *fi)` - Return the count of remaining bytes in the fuzz input
	- `size_t fi_consume_raw(FuzzInput *fi, void *out, size_t k)` - Consume up to k bytes, advancing the cursor by the actual number consumed
	- `uint8_t fi_(u8|u16le|u32le|u64le|i16le|i32le|i64le)(FuzzInput *fi)` - Consume the next 8/16/32/64 bits as an unsigned/signed integer in little-endian order
	- `bool fi_bool(FuzzInput *fi)` - Consume the next LSB as a boolean
	- `uint32_t fi_index(FuzzInput *fi, uint32_t bound)` - Consume a index in the range [0, bound) from the fuzz input
	- `uint32_t fi_(u32|i32)_range(FuzzInput *fi, uint32_t lo, uint32_t hi)` - Consume a unsigned/signed integer in the range [lo, hi) from the fuzz input
	- `size_t fi_length_bounded(FuzzInput *fi, size_t max)` - Consume a length in the range [0, max) from the fuzz input
	- `uint8_t *fi_blob(FuzzInput *fi, size_t len, size_t *out_len)` - Return a malloc'd blob of length len from the fuzz input, requires free() to be called on the returned pointer
	- `uint8_t *fi_blob_from_stream(FuzzInput *fi, size_t max_len, size_t *out_len)` - Return a malloc'd blob of length up to max_len from the fuzz input, requires free() to be called on the returned pointer
	- `char *fi_string(FuzzInput *fi, size_t max_len, bool allow_any)` - Return a malloc'd string of length up to max_len from the fuzz input, requires free() to be called on the returned pointer
	- `(float|double) fi_(float|double)(FuzzInput *fi, bool finite_only)` - Consume a float/double from the fuzz input
    - `uint8_t *fi_take_remaining(FuzzInput *fi, size_t *out_len)` - Return a malloc'd blob of the remaining bytes in the fuzz input, requires free() to be called on the returned pointer
"""