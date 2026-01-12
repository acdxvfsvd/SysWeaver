#ifndef FUZZ_H
#define FUZZ_H

#define _GNU_SOURCE

#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#include <string.h>
#include <stdlib.h>
#include <limits.h>
#include <float.h>
#include <glob.h>
#include <errno.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <linux/loop.h>
 #include <sys/mman.h>

// ---------- Configuration knobs (tune as you like) ----------
#ifndef FUZZ_MAX_STRING
#define FUZZ_MAX_STRING   4096u      // Max bytes to allocate for a fuzzed string
#endif
#ifndef FUZZ_MAX_BLOB
#define FUZZ_MAX_BLOB     (1u << 20) // Max bytes to allocate for an arbitrary blob (1 MiB)
#endif

// If you want incomplete reads to fail instead of padding/short reads, set to 1.
#ifndef FUZZ_STRICT_READ
#define FUZZ_STRICT_READ  0
#endif
// ------------------------------------------------------------

// Minimal data provider (like FuzzedDataProvider but in C).
typedef struct {
    const uint8_t *p;  // current cursor
    size_t         n;  // remaining bytes
} FuzzInput;

// Initialize from the raw fuzzer buffer.
static inline void fi_init(FuzzInput *fi, const uint8_t *data, size_t size) {
    fi->p = data;
    fi->n = size;
}

// Remaining bytes.
static inline size_t fi_remaining(const FuzzInput *fi) { return fi->n; }

// Consume up to k bytes, advancing the cursor by the actual number consumed.
static inline size_t fi_consume_raw(FuzzInput *fi, void *out, size_t k) {
    if (fi->n == 0 || k == 0) return 0;
    size_t take = (fi->n < k) ? fi->n : k;
    if (out && take) memcpy(out, fi->p, take);
    fi->p += take;
    fi->n -= take;
#if FUZZ_STRICT_READ
    if (take < k) return 0;  // indicate failure in strict mode
#endif
    return take;
}

// Consume a single byte (returns 0 if none remain).
static inline uint8_t fi_u8(FuzzInput *fi) {
    if (fi->n == 0) return 0;
    uint8_t v = *fi->p;
    fi->p++; fi->n--;
    return v;
}

// Consume little-endian unsigned integers (pads with zeros if short unless STRICT_READ).
static inline uint16_t fi_u16le(FuzzInput *fi) {
    uint8_t buf[2] = {0};
    size_t got = fi_consume_raw(fi, buf, 2);
#if FUZZ_STRICT_READ
    if (got < 2) return 0;
#endif
    return (uint16_t)( (uint16_t)buf[0] | ((uint16_t)buf[1] << 8) );
}

static inline uint32_t fi_u32le(FuzzInput *fi) {
    uint8_t buf[4] = {0};
    size_t got = fi_consume_raw(fi, buf, 4);
#if FUZZ_STRICT_READ
    if (got < 4) return 0;
#endif
    return  ((uint32_t)buf[0])        |
           (((uint32_t)buf[1]) << 8)  |
           (((uint32_t)buf[2]) << 16) |
           (((uint32_t)buf[3]) << 24);
}

static inline uint64_t fi_u64le(FuzzInput *fi) {
    uint8_t buf[8] = {0};
    size_t got = fi_consume_raw(fi, buf, 8);
#if FUZZ_STRICT_READ
    if (got < 8) return 0;
#endif
    return  ((uint64_t)buf[0])        |
           (((uint64_t)buf[1]) << 8)  |
           (((uint64_t)buf[2]) << 16) |
           (((uint64_t)buf[3]) << 24) |
           (((uint64_t)buf[4]) << 32) |
           (((uint64_t)buf[5]) << 40) |
           (((uint64_t)buf[6]) << 48) |
           (((uint64_t)buf[7]) << 56);
}

// Signed variants (two's complement reinterpret).
static inline int16_t fi_i16le(FuzzInput *fi) { return (int16_t)fi_u16le(fi); }
static inline int32_t fi_i32le(FuzzInput *fi) { return (int32_t)fi_u32le(fi); }
static inline int64_t fi_i64le(FuzzInput *fi) { return (int64_t)fi_u64le(fi); }

// Consume a bool (LSB of a byte).
static inline bool fi_bool(FuzzInput *fi) { return (fi_u8(fi) & 1u) != 0; }

// Return an index in [0, bound) (returns 0 if bound==0).
static inline uint32_t fi_index(FuzzInput *fi, uint32_t bound) {
    if (bound == 0) return 0;
    // Use 32 bits to keep it cheap; bias is OK for fuzzing.
    uint32_t r = fi_u32le(fi);
    return (uint32_t)(r % bound);
}

// Return an integer in [lo, hi] (works for both signed/unsigned ranges).
static inline uint32_t fi_u32_range(FuzzInput *fi, uint32_t lo, uint32_t hi) {
    if (lo > hi) { uint32_t t = lo; lo = hi; hi = t; }
    uint32_t span = hi - lo + 1u;
    return lo + fi_index(fi, span);
}
static inline int32_t fi_i32_range(FuzzInput *fi, int32_t lo, int32_t hi) {
    if (lo > hi) { int32_t t = lo; lo = hi; hi = t; }
    uint32_t span = (uint32_t)((int64_t)hi - (int64_t)lo + 1);
    return lo + (int32_t)fi_index(fi, span);
}

// Consume a bounded length (0..max), derived from the stream.
static inline size_t fi_length_bounded(FuzzInput *fi, size_t max) {
    if (max == 0) return 0;
    // Use 32 bits then clamp to max.
    uint32_t r = fi_u32le(fi);
    size_t len = (size_t)(r % (uint32_t)(max + (max > UINT32_MAX ? 0 : 1)));
    if (len > max) len = max;
    return len;
}

// Consume “len” bytes as a newly allocated blob (caller must free).
// Caps allocation at FUZZ_MAX_BLOB to prevent huge mallocs.
static inline uint8_t *fi_blob(FuzzInput *fi, size_t len, size_t *out_len) {
    if (len > FUZZ_MAX_BLOB) len = FUZZ_MAX_BLOB;
    uint8_t *buf = (uint8_t *)malloc(len ? len : 1);
    if (!buf) { if (out_len) *out_len = 0; return NULL; }
    size_t got = fi_consume_raw(fi, buf, len);
#if FUZZ_STRICT_READ
    if (got < len) { free(buf); if (out_len) *out_len = 0; return NULL; }
#endif
    if (out_len) *out_len = got;
    return buf;
}

// Consume a blob where the length itself comes from the stream (bounded by max_len).
static inline uint8_t *fi_blob_from_stream(FuzzInput *fi, size_t max_len, size_t *out_len) {
    size_t want = fi_length_bounded(fi, max_len);
    return fi_blob(fi, want, out_len);
}

// Consume a NUL-terminated C string (bytes from the stream), but:
//  - We take a length from the stream (bounded by max_len and FUZZ_MAX_STRING).
//  - We map bytes to printable ASCII unless you pass allow_any=true.
// Returns malloc'd, NUL-terminated string (never NULL; returns "" on OOM/empty).
static inline char *fi_string(FuzzInput *fi, size_t max_len, bool allow_any) {
    size_t want = fi_length_bounded(fi, max_len);
    if (want > FUZZ_MAX_STRING) want = FUZZ_MAX_STRING;
    char *s = (char *)malloc(want + 1);
    if (!s) {  // OOM fallback: return empty string to keep fuzzer running
        s = (char *)malloc(1);
        if (!s) return NULL; // extremely unlikely
        s[0] = '\0';
        return s;
    }
    size_t got = fi_consume_raw(fi, s, want);
#if FUZZ_STRICT_READ
    if (got < want) { free(s); char *z = (char*)malloc(1); if (!z) return NULL; z[0]='\0'; return z; }
#endif
    if (!allow_any) {
        for (size_t i = 0; i < got; ++i) {
            unsigned char b = (unsigned char)s[i];
            // Map to visible ASCII 0x20..0x7E (keeps parsers happier).
            s[i] = (char)(0x20 + (b % 95));
        }
    }
    s[got] = '\0';
    return s;
}

// Consume a float/double from raw bits; optionally force finite values.
static inline float  fi_float(FuzzInput *fi, bool finite_only) {
    union { uint32_t u; float f; } v;
    v.u = fi_u32le(fi);
    if (finite_only && !(v.f <= FLT_MAX && v.f >= -FLT_MAX)) {
        // Map NaN/Inf into a bounded range deterministically
        v.u = (v.u & 0x7FFFFF) | (127u << 23); // exponent=127 (~1.x range)
    }
    return v.f;
}
static inline double fi_double(FuzzInput *fi, bool finite_only) {
    union { uint64_t u; double d; } v;
    v.u = fi_u64le(fi);
    if (finite_only) {
        int exp = (int)((v.u >> 52) & 0x7FFu);
        if (exp == 0x7FF) { // NaN/Inf
            v.u = (v.u & ((1ULL<<52)-1)) | ((uint64_t)1023 << 52); // exponent=1023 (~1.x)
        }
    }
    return v.d;
}

// Split off a sub-view from current stream (length drawn from stream, bounded by max_len).
// Useful if the target API expects an inner buffer/section.
static inline FuzzInput fi_slice(FuzzInput *fi, size_t max_len) {
    size_t want = fi_length_bounded(fi, max_len);
    if (want > fi->n) want = fi->n;
    FuzzInput sub = { fi->p, want };
    fi->p += want; fi->n -= want;
    return sub;
}

// Optional helper: consume remaining bytes into an allocated blob.
static inline uint8_t *fi_take_remaining(FuzzInput *fi, size_t *out_len) {
    size_t want = fi->n;
    if (want > FUZZ_MAX_BLOB) want = FUZZ_MAX_BLOB;
    return fi_blob(fi, want, out_len);
}

static char g_devices[1024][1024];
static size_t g_devices_count = 0;
static size_t g_devices_capacity = 1024;

static int enumerate_devices_append(const char *pattern) {
    if (!pattern) { errno = EINVAL; return -1; }

    glob_t g;
    memset(&g, 0, sizeof(g));
    int gr = glob(pattern, GLOB_NOSORT, NULL, &g);
    if (gr == GLOB_NOSPACE) { globfree(&g); errno = ENOMEM; return -1; }
    if (gr == GLOB_ABORTED) { globfree(&g); errno = EIO;    return -1; }
    if (gr == GLOB_NOMATCH) { globfree(&g); return 0; } // nothing matched; not an error

    /* First pass: count eligible device nodes */
    size_t eligible = 0;
    for (size_t i = 0; i < g.gl_pathc; i++) {
        struct stat st;
        if (stat(g.gl_pathv[i], &st) == 0 &&
            (S_ISCHR(st.st_mode) || S_ISBLK(st.st_mode))) {
            eligible++;
        }
    }
    if (eligible == 0) { globfree(&g); return 0; }

    if (g_devices_count + eligible > g_devices_capacity) { globfree(&g); return -1; }

    size_t added = 0;
    for (size_t i = 0; i < g.gl_pathc; i++) {
        const char *p = g.gl_pathv[i];
        struct stat st;
        if (stat(p, &st) != 0) continue;
        if (!S_ISCHR(st.st_mode) && !S_ISBLK(st.st_mode)) continue;

        strncpy(g_devices[g_devices_count], p, sizeof(g_devices[0]));
        g_devices[g_devices_count][sizeof(g_devices[0]) - 1] = '\0';
        g_devices_count++;
        fprintf(stderr, "Registered device: %s\n", g_devices[g_devices_count - 1]);
        added++;
    }
    globfree(&g);
    return (int)added;
}

static int open_one(int index, int flags) {
    if (g_devices_count == 0) { fprintf(stderr, "No devices registered\n"); return -1; }
    index = index % g_devices_count;
    return open(g_devices[index], flags);
}


// ---------------------- Pool configuration ----------------------
#ifndef HARNESS_POOL_SIZE
#define HARNESS_POOL_SIZE (16777216)    // 16 MiB
#endif
#ifndef HARNESS_POOL_DEFAULT_ALIGN
#define HARNESS_POOL_DEFAULT_ALIGN (16u)
#endif

static unsigned char g_pool[HARNESS_POOL_SIZE];
static size_t        g_pool_off = 0;

// ---------------------- Small utilities ----------------------
static inline size_t hpool_min_sz(size_t a, size_t b) { return a < b ? a : b; }

// Round up x to next multiple of align (align must be power-of-two-ish; we clamp otherwise)
static inline size_t hpool_align_up(size_t x, size_t align) {
    if (align == 0) align = 1;
    // clamp ridiculous aligns to a sane default
    if (align > 4096) align = HARNESS_POOL_DEFAULT_ALIGN;
    const size_t mask = align - 1;
    return (x + mask) & ~mask;
}

static inline size_t hpool_remaining(void) {
    return (g_pool_off <= HARNESS_POOL_SIZE) ? (HARNESS_POOL_SIZE - g_pool_off) : 0;
}

// ---------------------- Public API ----------------------

// Reset allocator to empty.
static inline void pool_reset(void) {
    g_pool_off = 0;
}

// Return current checkpoint offset; you can later restore to this point.
static inline size_t pool_checkpoint(void) {
    return g_pool_off;
}

// Restore allocator to a previous checkpoint (silently clamps).
static inline void pool_restore(size_t mark) {
    g_pool_off = (mark <= HARNESS_POOL_SIZE) ? mark : HARNESS_POOL_SIZE;
}

// Allocate n bytes with alignment 'align'. Returns NULL on overflow/oom.
// Memory is uninitialized; use pool_zalloc if you need zeroed bytes.
static inline void *pool_alloc(size_t n, size_t align) {
    if (n == 0) return NULL;
    size_t aligned = hpool_align_up(g_pool_off, align ? align : HARNESS_POOL_DEFAULT_ALIGN);
    if (aligned < g_pool_off) return NULL; // overflow
    if (aligned > HARNESS_POOL_SIZE) return NULL;
    if (n > HARNESS_POOL_SIZE - aligned) return NULL;
    void *p = &g_pool[aligned];
    g_pool_off = aligned + n;
    return p;
}

// Zero-initialized allocation.
static inline void *pool_zalloc(size_t n, size_t align) {
    void *p = pool_alloc(n, align);
    if (p) memset(p, 0, n);
    return p;
}

// Allocate 'n' bytes and fill from the fuzzer stream (pads with zeros if short).
static inline void *pool_copy_from_stream(FuzzInput *fi, size_t n) {
    if (n == 0) return NULL;
    void *dst = pool_alloc(n, HARNESS_POOL_DEFAULT_ALIGN);
    if (!dst) return NULL;
    size_t got = fi_consume_raw(fi, dst, n);
    if (got < n) {
        // pad with zeros if input is shorter
        memset((unsigned char *)dst + got, 0, n - got);
    }
    return dst;
}

// Produce a NUL-terminated string from fuzzer bytes, up to max_len.
// The returned pointer lives in the pool and must not be freed.
static inline char *pool_string_from_stream(FuzzInput *fi, size_t max_len) {
    // Ensure at least 1 for the terminator
    size_t len = fi_length_bounded(fi, (max_len > 0 ? max_len : 1));
    if (len == 0) {
        // still return a valid empty string
        char *p = (char *)pool_zalloc(1, 1);
        return p;
    }
    char *p = (char *)pool_alloc(len + 1, 1);
    if (!p) return NULL;
    size_t got = fi_consume_raw(fi, p, len);
    if (got < len) memset(p + got, 0, len - got);
    p[len] = '\0';
    return p;
}

// Build an iovec array and back buffers from the pool, filled from the fuzzer stream.
// - max_vecs: upper bound on vector count (>=1 recommended)
// - max_total: upper bound on total payload bytes across all iovecs
// - out_cnt: actual vector count returned
// - out_total: total bytes across vectors (can be 0)
// Returns a pointer to iovec array in the pool (or NULL on allocation failure).
static inline struct iovec *pool_make_iovec(FuzzInput *fi,
                                            size_t max_vecs,
                                            size_t max_total,
                                            size_t *out_cnt,
                                            size_t *out_total)
{
    if (!out_cnt || !out_total) return NULL;
    *out_cnt = 0;
    *out_total = 0;

    if (max_vecs == 0) return NULL;
    size_t cnt = 1 + (fi_u32_range(fi, 0, (uint32_t)max_vecs)); // in [1, max_vecs]
    size_t total_budget = max_total;
    if (total_budget == 0) total_budget = 1; // permit zero-length iovecs, but keep a tiny budget for alignment

    // Allocate the iovec array first
    struct iovec *iov = (struct iovec *)pool_alloc(cnt * sizeof(struct iovec), _Alignof(struct iovec));
    if (!iov) return NULL;

    for (size_t i = 0; i < cnt; ++i) {
        size_t remaining = total_budget - *out_total;
        // allow zero-length entries, but avoid overflows
        size_t want = (remaining == 0) ? 0 : fi_length_bounded(fi, remaining);
        if (want > remaining) want = remaining;

        if (want == 0) {
            // POSIX allows base=NULL when len==0
            iov[i].iov_base = NULL;
            iov[i].iov_len  = 0;
        } else {
            void *buf = pool_alloc(want, HARNESS_POOL_DEFAULT_ALIGN);
            if (!buf) {
                // out of pool — gracefully truncate here
                iov[i].iov_base = NULL;
                iov[i].iov_len  = 0;
                cnt = i + 1; // cap actual count
                break;
            }
            size_t got = fi_consume_raw(fi, buf, want);
            if (got < want) {
                // zero-pad tail to keep deterministic content length
                memset((unsigned char *)buf + got, 0, want - got);
            }
            iov[i].iov_base = buf;
            iov[i].iov_len  = want;
            *out_total += want;
        }
    }

    *out_cnt = cnt;
    return iov;
}

// Optionally: allocate a page-aligned slice (useful for mmap/CTL payloads).
static inline void *pool_page_aligned(FuzzInput *fi, size_t len, size_t page_size) {
    if (page_size == 0) page_size = 4096;
    void *p = pool_alloc(len, page_size);
    if (!p) return NULL;
    size_t got = fi_consume_raw(fi, p, len);
    if (got < len) memset((unsigned char *)p + got, 0, len - got);
    return p;
}

// ---------------------- Mount helpers ----------------------
#ifndef MNT_DETACH
#define MNT_DETACH 2
#endif

#ifndef MS_NOSYMFOLLOW
#define MS_NOSYMFOLLOW 0
#endif

#ifndef LO_FLAGS_AUTOCLEAR
#define LO_FLAGS_AUTOCLEAR 4
#endif

// ------------- small, heap-free utils -------------

static inline int x_memfd_create(const char *name, unsigned int flags) {
#ifdef MFD_CLOEXEC
    (void)name;
    (void)flags;
#endif
#ifdef SYS_memfd_create
    return (int)syscall(SYS_memfd_create, name, flags);
#else
    errno = ENOSYS;
    return -1;
#endif
}

static inline ssize_t x_write_all(int fd, const void *buf, size_t len) {
    const unsigned char *p = (const unsigned char *)buf;
    size_t off = 0;
    while (off < len) {
        ssize_t n = write(fd, p + off, len - off);
        if (n > 0) { off += (size_t)n; continue; }
        if (n == -1 && (errno == EINTR)) continue;
        if (n == -1 && (errno == EAGAIN)) { usleep(1000); continue; }
        return -1;
    }
    return (ssize_t)off;
}

static inline void safe_close(int *fdp) {
    if (fdp && *fdp >= 0) { close(*fdp); *fdp = -1; }
}

static inline void make_mountpoint_path(char *dst, size_t cap, const char *fs) {
    // /mnt/<fs>-img
    if (!dst || cap == 0) return;
    if (!fs || !*fs) fs = "img";
    // clamp fs to avoid path traversal
    char clean[64];
    size_t j = 0;
    for (size_t i = 0; fs[i] && j + 1 < sizeof(clean); ++i) {
        char c = fs[i];
        if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
            (c >= '0' && c <= '9') || c == '_' || c == '-' )
            clean[j++] = c;
    }
    clean[j] = '\0';
    if (clean[0] == '\0') snprintf(clean, sizeof(clean), "img");
    snprintf(dst, cap, "/mnt/%s-img", clean);
}

// ------------- small state table (no heap) -------------

#ifndef FS_IMG_MAX
#define FS_IMG_MAX 8
#endif

struct fs_img_slot {
    char   fs_name[64];
    char   mnt_path[160];
    char   loop_path[32];
    int    loop_fd;
    int    backing_fd;   // memfd fd
    bool   mounted;
};

static struct fs_img_slot g_fs_slots[FS_IMG_MAX];

static int slot_find(const char *fs) {
    if (!fs || !*fs) return -1;
    for (int i = 0; i < FS_IMG_MAX; ++i) {
        if (g_fs_slots[i].fs_name[0] != '\0' && strcmp(g_fs_slots[i].fs_name, fs) == 0)
            return i;
    }
    return -1;
}

static int slot_alloc(const char *fs, const char *mnt) {
    for (int i = 0; i < FS_IMG_MAX; ++i) {
        if (g_fs_slots[i].fs_name[0] == '\0') {
            // init slot
            memset(&g_fs_slots[i], 0, sizeof(g_fs_slots[i]));
            snprintf(g_fs_slots[i].fs_name, sizeof(g_fs_slots[i].fs_name), "%s", fs ? fs : "img");
            snprintf(g_fs_slots[i].mnt_path, sizeof(g_fs_slots[i].mnt_path), "%s", mnt ? mnt : "");
            g_fs_slots[i].loop_path[0] = '\0';
            g_fs_slots[i].loop_fd = -1;
            g_fs_slots[i].backing_fd = -1;
            g_fs_slots[i].mounted = false;
            return i;
        }
    }
    return -1;
}

static void slot_clear(int idx) {
    if (idx < 0 || idx >= FS_IMG_MAX) return;
    memset(&g_fs_slots[idx], 0, sizeof(g_fs_slots[idx]));
    g_fs_slots[idx].loop_fd = -1;
    g_fs_slots[idx].backing_fd = -1;
}

// ------------- loop device helpers -------------

static int loop_get_free(char *out_path, size_t cap) {
    int ctl = open("/dev/loop-control", O_RDWR | O_CLOEXEC);
    if (ctl >= 0) {
        int n = ioctl(ctl, LOOP_CTL_GET_FREE);
        safe_close(&ctl);
        if (n >= 0) {
            if (out_path && cap) snprintf(out_path, cap, "/dev/loop%d", n);
            return 0;
        }
    }
    // Fallback scan: /dev/loop0..63 (small range)
    for (int i = 0; i < 64; ++i) {
        char p[32];
        snprintf(p, sizeof(p), "/dev/loop%d", i);
        int fd = open(p, O_RDWR | O_CLOEXEC);
        if (fd >= 0) {
            // check if unused by attempting to set FD with invalid -1 (will fail), but we only want a path we can open
            // We'll just take the first one we can open; actual attach below will tell us if busy.
            safe_close(&fd);
            if (out_path && cap) snprintf(out_path, cap, "%s", p);
            return 0;
        }
    }
    errno = ENODEV;
    return -1;
}

static int loop_attach(const char *loop_path, int backing_fd, int *out_loop_fd) {
    if (!loop_path || backing_fd < 0 || !out_loop_fd) { errno = EINVAL; return -1; }
    int lfd = open(loop_path, O_RDWR | O_CLOEXEC);
    if (lfd < 0) return -1;

    if (ioctl(lfd, LOOP_SET_FD, backing_fd) < 0) {
        safe_close(&lfd);
        return -1;
    }

    struct loop_info64 info;
    memset(&info, 0, sizeof(info));
    info.lo_flags = LO_FLAGS_AUTOCLEAR; // auto-detach when last fd is closed
    // leave lo_file_name empty; kernel fills
    if (ioctl(lfd, LOOP_SET_STATUS64, &info) < 0) {
        // Best-effort: try to clear and bail
        (void)ioctl(lfd, LOOP_CLR_FD, 0);
        safe_close(&lfd);
        return -1;
    }

    *out_loop_fd = lfd;
    return 0;
}

// ------------- public API -------------

static int fs_mount_image(const char *fs, const void *buf, size_t len) {
    if (!buf || len == 0) { errno = EINVAL; return -1; }

    // Prepare mountpoint path
    char mnt[160];
    make_mountpoint_path(mnt, sizeof(mnt), fs);

    // If an existing slot for this fs exists, try to unmount first (best-effort)
    int sidx = slot_find(fs);
    if (sidx >= 0) {
        // best-effort umount if mounted
        if (g_fs_slots[sidx].mounted) {
            (void)umount2(g_fs_slots[sidx].mnt_path, MNT_DETACH);
            g_fs_slots[sidx].mounted = false;
        }
        if (g_fs_slots[sidx].loop_fd >= 0) {
            (void)ioctl(g_fs_slots[sidx].loop_fd, LOOP_CLR_FD, 0);
            safe_close(&g_fs_slots[sidx].loop_fd);
        }
        safe_close(&g_fs_slots[sidx].backing_fd);
        slot_clear(sidx);
    }

    // Create directory if needed
    (void)mkdir(mnt, 0755);

    // Create anonymous file and write image
    int memfd = x_memfd_create("fsimg", MFD_CLOEXEC);
    if (memfd < 0) return -1;

    // Pre-size for fewer copies
    (void)ftruncate(memfd, (off_t)len);
    if (x_write_all(memfd, buf, len) < 0) {
        safe_close(&memfd);
        return -1;
    }
    // Rewind for loop
    (void)lseek(memfd, 0, SEEK_SET);

    // Obtain a loop device path
    char loop_path[32];
    if (loop_get_free(loop_path, sizeof(loop_path)) < 0) {
        safe_close(&memfd);
        return -1;
    }

    // Attach to loop
    int lfd = -1;
    if (loop_attach(loop_path, memfd, &lfd) < 0) {
        safe_close(&memfd);
        return -1;
    }

    // Mount flags: non-suid/noexec/nodev to reduce risk
    unsigned long mflags = MS_NODEV | MS_NOSUID | MS_NOEXEC | MS_NODIRATIME | MS_NOATIME | MS_NOSYMFOLLOW;

    // Try to mount; pass no data options by default
    int rc = mount(loop_path, mnt, fs ? fs : "", mflags, NULL);
    if (rc < 0) {
        // Clean up loop
        (void)ioctl(lfd, LOOP_CLR_FD, 0);
        safe_close(&lfd);
        safe_close(&memfd);
        return -1;
    }

    // Record in slot table
    int idx = slot_alloc(fs ? fs : "img", mnt);
    if (idx < 0) {
        // Still mounted; try to unmount and detach
        (void)umount2(mnt, MNT_DETACH);
        (void)ioctl(lfd, LOOP_CLR_FD, 0);
        safe_close(&lfd);
        safe_close(&memfd);
        errno = ENOSPC;
        return -1;
    }
    snprintf(g_fs_slots[idx].loop_path, sizeof(g_fs_slots[idx].loop_path), "%s", loop_path);
    g_fs_slots[idx].loop_fd   = lfd;
    g_fs_slots[idx].backing_fd= memfd;
    g_fs_slots[idx].mounted   = true;

    return rc;
}

static void fs_umount(const char *fs) {
    int idx = slot_find(fs);
    if (idx < 0) return;

    // Best-effort unmount
    if (g_fs_slots[idx].mounted) {
        (void)umount2(g_fs_slots[idx].mnt_path, MNT_DETACH);
        g_fs_slots[idx].mounted = false;
    }

    // Detach loop and close fds
    if (g_fs_slots[idx].loop_fd >= 0) {
        (void)ioctl(g_fs_slots[idx].loop_fd, LOOP_CLR_FD, 0);
        safe_close(&g_fs_slots[idx].loop_fd);
    }
    safe_close(&g_fs_slots[idx].backing_fd);

    // Optionally keep mountpoint dir; do not rmdir to avoid racing external orchestrators
    slot_clear(idx);
}

int Fuzz(uint8_t *data, size_t size);

#endif