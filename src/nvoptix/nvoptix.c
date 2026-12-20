/*
 * nvoptix.dll for Wine: hands Windows programs the NVIDIA OptiX library of the Linux driver
 * (libnvoptix.so.1).
 *
 * OptiX exports a single function, optixQueryFunctionTable(); everything else goes through the
 * table it fills. The Linux table holds System V functions, a Windows program calls with the
 * Microsoft x64 convention, so every entry is replaced by a thunk. All OptiX API arguments are
 * integers or pointers (no floats, no structs by value, at most 12 arguments), so one generic
 * 16-argument thunk per table slot works for every ABI version. The log callback goes the other
 * way (Linux calls Windows code) and gets its own wrapper.
 *
 * Copyright (c) 2026 Zyanar-max. MIT License (see LICENSE).
 */

#define _GNU_SOURCE
#include <stdarg.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <dlfcn.h>
#include <elf.h>
#include <link.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>
#include <sys/mman.h>

#include "windef.h"
#include "winbase.h"
#include "wine/debug.h"

WINE_DEFAULT_DEBUG_CHANNEL(nvoptix);

typedef uintptr_t U;
typedef U (*sysv_fn)(U, U, U, U, U, U, U, U, U, U, U, U, U, U, U, U);
typedef int (*sysv_query_fn)(int, unsigned int, void *, const void **, void *, size_t);
typedef void (WINAPI *win_log_cb)(unsigned int level, const char *tag, const char *message, void *cbdata);

#define MAX_SLOTS 192
#define SLOT_DEVICE_CONTEXT_CREATE   2   /* same position in every ABI so far (7.0 .. 9.1) */
#define SLOT_SET_LOG_CALLBACK        5

#define OPTIX_SUCCESS                       0
#define OPTIX_ERROR_LIBRARY_NOT_FOUND    7804
#define OPTIX_ERROR_ENTRY_SYMBOL_NOT_FOUND 7805
#define OPTIX_ERROR_FUNCTION_TABLE_SIZE_MISMATCH 7806

static sysv_fn real[MAX_SLOTS];
static void *lib;

/* ---- log callback: Linux -> Windows ---------------------------------------------------- */

struct log_ctx { win_log_cb func; void *data; };

static void sysv_log_cb(unsigned int level, const char *tag, const char *message, void *cbdata)
{
    struct log_ctx *ctx = cbdata;
    TRACE("optix log %u [%s] %s\n", level, tag, message);
    if (ctx && ctx->func) ctx->func(level, tag, message, ctx->data);
}

static int log_cb_disabled(void)
{
    const char *e = getenv("NVOPTIX_NO_LOG_CALLBACK");
    return e && *e && *e != '0';
}

static struct log_ctx *wrap_log(win_log_cb func, void *data)
{
    struct log_ctx *ctx;
    if (!func || log_cb_disabled()) return NULL;
    if (!(ctx = malloc(sizeof(*ctx)))) return NULL;    /* one per context, never freed: tiny */
    ctx->func = func;
    ctx->data = data;
    return ctx;
}

/* ---- the thunks ------------------------------------------------------------------------- */

static U call_slot(int slot, U a, U b, U c, U d, U e, U f, U g, U h,
                   U i, U j, U k, U l, U m, U n, U o, U p)
{
    U ret;

    if (slot == SLOT_DEVICE_CONTEXT_CREATE && b)
    {
        /* OptixDeviceContextOptions: { logCallbackFunction, logCallbackData, level, validation } */
        U opts[3];
        struct log_ctx *ctx;
        memcpy(opts, (void *)b, sizeof(opts));
        ctx = wrap_log((win_log_cb)opts[0], (void *)opts[1]);
        opts[0] = ctx ? (U)sysv_log_cb : 0;
        opts[1] = (U)ctx;
        ret = real[slot](a, (U)opts, c, d, e, f, g, h, i, j, k, l, m, n, o, p);
    }
    else if (slot == SLOT_SET_LOG_CALLBACK)
    {
        struct log_ctx *ctx = wrap_log((win_log_cb)b, (void *)c);
        ret = real[slot](a, ctx ? (U)sysv_log_cb : 0, (U)ctx, d, e, f, g, h, i, j, k, l, m, n, o, p);
    }
    else
        ret = real[slot](a, b, c, d, e, f, g, h, i, j, k, l, m, n, o, p);

    if (slot >= 2) TRACE("slot %d (%#lx, %#lx, %#lx, %#lx) -> %ld\n", slot,
                         (unsigned long)a, (unsigned long)b, (unsigned long)c, (unsigned long)d, (long)ret);
    if (slot >= 2 && ret) WARN("slot %d failed: %ld\n", slot, (long)ret);
    return ret;
}

#define THUNK(g, d) \
    static U WINAPI thunk_##g##_##d(U a, U b, U c, U d_, U e, U f, U g_, U h, \
                                    U i, U j, U k, U l, U m, U n, U o, U p) \
    { return call_slot((g) * 8 + (d), a, b, c, d_, e, f, g_, h, i, j, k, l, m, n, o, p); }
#define G(g) THUNK(g, 0) THUNK(g, 1) THUNK(g, 2) THUNK(g, 3) THUNK(g, 4) THUNK(g, 5) THUNK(g, 6) THUNK(g, 7)
#define R(g) (void *)thunk_##g##_0, (void *)thunk_##g##_1, (void *)thunk_##g##_2, (void *)thunk_##g##_3, \
             (void *)thunk_##g##_4, (void *)thunk_##g##_5, (void *)thunk_##g##_6, (void *)thunk_##g##_7,

/* slot = group * 8 + digit; 24 groups = 192 slots (OptiX 9.1 uses 62) */
G(0) G(1) G(2) G(3) G(4) G(5) G(6) G(7) G(8) G(9) G(10) G(11)
G(12) G(13) G(14) G(15) G(16) G(17) G(18) G(19) G(20) G(21) G(22) G(23)

static void * const thunks[MAX_SLOTS] =
{
    R(0) R(1) R(2) R(3) R(4) R(5) R(6) R(7) R(8) R(9) R(10) R(11)
    R(12) R(13) R(14) R(15) R(16) R(17) R(18) R(19) R(20) R(21) R(22) R(23)
};

/* ---- denoiser weights path ----------------------------------------------------------------
 * libnvoptix reads /usr/share/nvidia/nvoptix.bin, a fixed path. In a Flatpak sandbox (Bottles)
 * /usr is the runtime and the driver files live in the GL extension instead
 * (/usr/lib/x86_64-linux-gnu/GL/nvidia-<ver>/share/nvidia). The file functions libnvoptix
 * imports are redirected (only in libnvoptix, through its GOT) to the first place that has it. */

static const char share_prefix[] = "/usr/share/nvidia/";
static char lib_share_dir[4096];

static const char *remap(const char *path, char *buf, size_t size)
{
    const char *dirs[3], *rest;
    int i;

    if (!path || strncmp(path, share_prefix, sizeof(share_prefix) - 1)) return path;
    if (!access(path, F_OK)) return path;
    rest = path + sizeof(share_prefix) - 1;
    dirs[0] = getenv("NVOPTIX_SHARE_DIR");
    dirs[1] = lib_share_dir[0] ? lib_share_dir : NULL;
    dirs[2] = "/run/host/usr/share/nvidia/";
    for (i = 0; i < 3; i++)
    {
        if (!dirs[i] || !*dirs[i]) continue;
        snprintf(buf, size, "%s/%s", dirs[i], rest);
        if (!access(buf, F_OK))
        {
            TRACE("%s -> %s\n", path, buf);
            return buf;
        }
    }
    WARN("%s not found in the sandbox either\n", path);
    return path;
}

static FILE *hook_fopen(const char *path, const char *mode)
{
    char buf[4096];
    return fopen(remap(path, buf, sizeof(buf)), mode);
}

static int hook_open(const char *path, int flags, ...)
{
    char buf[4096];
    mode_t mode = 0;
    if (flags & (O_CREAT | O_TMPFILE))
    {
        va_list args;
        va_start(args, flags);
        mode = va_arg(args, mode_t);
        va_end(args);
    }
    return open(remap(path, buf, sizeof(buf)), flags, mode);
}

static int hook_access(const char *path, int how)
{
    char buf[4096];
    return access(remap(path, buf, sizeof(buf)), how);
}

static void hook_got(void *handle)
{
    static const struct { const char *name; void *func; } hooks[] =
    {
        { "fopen", hook_fopen }, { "fopen64", hook_fopen },
        { "open", hook_open }, { "open64", hook_open },
        { "access", hook_access },
    };
    struct link_map *map;
    ElfW(Dyn) *dyn;
    ElfW(Sym) *symtab = NULL;
    const char *strtab = NULL;
    ElfW(Rela) *rel[2] = { NULL, NULL };
    size_t relsz[2] = { 0, 0 }, i, n;
    long page = sysconf(_SC_PAGESIZE);
    int r, patched = 0;
    Dl_info info;
    char *p;

#define ABS(v) ((uintptr_t)(v) < map->l_addr ? map->l_addr + (uintptr_t)(v) : (uintptr_t)(v))
    if (dlinfo(handle, RTLD_DI_LINKMAP, &map) || !map) return;
    for (dyn = map->l_ld; dyn->d_tag != DT_NULL; dyn++)
    {
        switch (dyn->d_tag)
        {
        case DT_SYMTAB:   symtab = (ElfW(Sym) *)ABS(dyn->d_un.d_ptr); break;
        case DT_STRTAB:   strtab = (const char *)ABS(dyn->d_un.d_ptr); break;
        case DT_JMPREL:   rel[0] = (ElfW(Rela) *)ABS(dyn->d_un.d_ptr); break;
        case DT_PLTRELSZ: relsz[0] = dyn->d_un.d_val; break;
        case DT_RELA:     rel[1] = (ElfW(Rela) *)ABS(dyn->d_un.d_ptr); break;
        case DT_RELASZ:   relsz[1] = dyn->d_un.d_val; break;
        }
    }
#undef ABS
    if (!symtab || !strtab) return;

    for (r = 0; r < 2; r++)
    {
        if (!rel[r]) continue;
        for (i = 0; i < relsz[r] / sizeof(ElfW(Rela)); i++)
        {
            unsigned long type = ELF64_R_TYPE(rel[r][i].r_info);
            const char *name;
            void **slot;
            if (type != R_X86_64_JUMP_SLOT && type != R_X86_64_GLOB_DAT) continue;
            name = strtab + symtab[ELF64_R_SYM(rel[r][i].r_info)].st_name;
            for (n = 0; n < sizeof(hooks) / sizeof(hooks[0]); n++)
            {
                if (strcmp(name, hooks[n].name)) continue;
                slot = (void **)(map->l_addr + rel[r][i].r_offset);
                p = (char *)((uintptr_t)slot & ~(uintptr_t)(page - 1));
                if (mprotect(p, page, PROT_READ | PROT_WRITE)) break;  /* RELRO page: stays RW */
                *slot = hooks[n].func;
                patched++;
                break;
            }
        }
    }

    if (dladdr(dlsym(handle, "optixQueryFunctionTable"), &info) && info.dli_fname)
    {
        char *slash;
        snprintf(lib_share_dir, sizeof(lib_share_dir), "%s", info.dli_fname);
        if ((slash = strrchr(lib_share_dir, '/')))
        {
            *slash = 0;
            strncat(lib_share_dir, "/../share/nvidia", sizeof(lib_share_dir) - strlen(lib_share_dir) - 1);
        }
        else lib_share_dir[0] = 0;
    }
    TRACE("libnvoptix: %d file imports redirected, driver share dir %s\n", patched, lib_share_dir);
}

/* ---- the export --------------------------------------------------------------------------- */

int WINAPI optixQueryFunctionTable(int abi, unsigned int num_options, void *option_keys,
                                   const void **option_values, void *table, size_t size)
{
    sysv_query_fn query;
    size_t count = size / sizeof(void *), s;
    void **out = table;
    int ret;

    TRACE("abi %d, options %u, table %p, size %lu (%lu slots)\n", abi, num_options, table,
          (unsigned long)size, (unsigned long)count);

    if (count > MAX_SLOTS)
    {
        ERR("ABI %d table has %lu slots, this build handles %d\n", abi, (unsigned long)count, MAX_SLOTS);
        return OPTIX_ERROR_FUNCTION_TABLE_SIZE_MISMATCH;
    }
    if (!lib)
    {
        if (!(lib = dlopen("libnvoptix.so.1", RTLD_NOW)))
        {
            ERR("libnvoptix.so.1: %s\n", dlerror());
            return OPTIX_ERROR_LIBRARY_NOT_FOUND;
        }
        hook_got(lib);
    }
    if (!(query = (sysv_query_fn)dlsym(lib, "optixQueryFunctionTable")))
    {
        ERR("optixQueryFunctionTable not in libnvoptix.so.1\n");
        return OPTIX_ERROR_ENTRY_SYMBOL_NOT_FOUND;
    }

    memset(real, 0, sizeof(real));
    if ((ret = query(abi, num_options, option_keys, option_values, real, size)))
    {
        WARN("libnvoptix refused ABI %d: %d\n", abi, ret);
        return ret;
    }
    for (s = 0; s < count; s++)
        out[s] = real[s] ? thunks[s] : NULL;

    TRACE("ABI %d ready\n", abi);
    return OPTIX_SUCCESS;
}
