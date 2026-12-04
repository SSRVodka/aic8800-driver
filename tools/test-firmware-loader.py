#!/usr/bin/env python3
"""Exercise the real firmware helper with injected kernel API failures.

Runs in userspace; does not install/load modules or claim hardware validation.
"""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MOCK = r"""
#ifndef AICWF_TEST_MOCK_H
#define AICWF_TEST_MOCK_H
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint32_t u32;
struct device { int id; };
struct firmware { size_t size; const unsigned char *data; };
int request_firmware(const struct firmware **, const char *, struct device *);
void release_firmware(const struct firmware *);
void *vmalloc(size_t);
#define pr_err(...) ((void)0)
#define pr_info(...) ((void)0)
#endif
"""
TEST = r"""
#include "aicwf_firmware.h"

static unsigned char payload[] = {0, 1, 2, 255, 4, 5, 6};
static struct firmware fixture;
static struct device device = {1};
static int request_error, alloc_failure, requests, releases, allocations;
static const char *expected_name;

int request_firmware(const struct firmware **fw, const char *name,
                     struct device *dev)
{
    requests++;
    assert(dev == &device);
    assert(!strcmp(name, expected_name));
    if (request_error)
        return request_error;
    *fw = &fixture;
    return 0;
}

void release_firmware(const struct firmware *fw)
{
    assert(fw == &fixture);
    releases++;
    /* Ensure callers receive an independent copy before releasing firmware. */
    memset(payload, 0xa5, sizeof(payload));
}

void *vmalloc(size_t size)
{
    allocations++;
    return alloc_failure ? NULL : malloc(size);
}

static void reset(void)
{
    const unsigned char original[] = {0, 1, 2, 255, 4, 5, 6};
    memcpy(payload, original, sizeof(payload));
    fixture.size = sizeof(payload);
    fixture.data = payload;
    request_error = alloc_failure = requests = releases = allocations = 0;
    expected_name = "aic8800D80/fmacfw_8800d80_u02.bin";
}

static void expect_failure(int error, int released, int allocated)
{
    u32 *buf = (void *)1;
    assert(aicwf_request_firmware_copy(&buf, expected_name, &device) == error);
    assert(buf == NULL);
    assert(requests == 1 && releases == released && allocations == allocated);
}

int main(void)
{
    const unsigned char original[] = {0, 1, 2, 255, 4, 5, 6};
    const char *paths[] = {
        "/lib/firmware/aic8800D80/fmacfw_8800d80_u02.bin",
        "/usr/lib/firmware/aic8800D80/fmacfw_8800d80_u02.bin",
    };
    size_t i;
    u32 *buf;

    for (i = 0; i < sizeof(paths) / sizeof(paths[0]); i++) {
        reset();
        assert(aicwf_request_firmware_copy(&buf, aicwf_firmware_name(paths[i]),
                                          &device) == sizeof(payload));
        assert(buf && (void *)buf != payload);
        assert(!memcmp(buf, original, sizeof(original)));
        assert(requests == 1 && releases == 1 && allocations == 1);
        free(buf);
    }
    /* Prefix matching must not redirect custom or similarly named paths. */
    assert(aicwf_firmware_name("/vendor/etc/firmware/fw.bin") == NULL);
    assert(aicwf_firmware_name("/lib/firmware-backup/fw.bin") == NULL);
    assert(aicwf_firmware_name("/usr/lib/firmware-backup/fw.bin") == NULL);
    assert(aicwf_firmware_name("/lib/firmware") == NULL);
    assert(!strcmp(aicwf_firmware_name("/lib/firmware/aic8800D80/config.txt"),
                   "aic8800D80/config.txt"));

    reset(); request_error = -ENOENT; expect_failure(-ENOENT, 0, 0);
    reset(); request_error = -EACCES; expect_failure(-EACCES, 0, 0);
    reset(); fixture.size = 0; expect_failure(-EINVAL, 1, 0);
    reset(); fixture.size = (size_t)INT_MAX + 1; expect_failure(-EFBIG, 1, 0);
    reset(); alloc_failure = 1; expect_failure(-ENOMEM, 1, 1);
    puts("PASS: firmware paths, data ownership, errno propagation, size and allocation failures");
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix="aic8800-firmware-test-") as directory:
    work = Path(directory)
    (work / "linux").mkdir()
    (work / "mock.h").write_text(MOCK)
    for header in ("errno", "firmware", "kernel", "string", "vmalloc"):
        (work / "linux" / f"{header}.h").write_text('#include "../mock.h"\n')
    # glibc errno.h itself includes linux/errno.h; provide constants via asm.
    (work / "linux/errno.h").write_text('#include <asm/errno.h>\n')
    (work / "test.c").write_text(TEST)
    binary = work / "test"
    subprocess.run(shlex.split(os.environ.get("CC", "cc")) + [
        "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-g",
        "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
        "-I", str(work), "-I", str(ROOT / "drivers/aic8800"),
        str(work / "test.c"), "-o", str(binary),
    ], check=True)
    subprocess.run([str(binary)], check=True)
