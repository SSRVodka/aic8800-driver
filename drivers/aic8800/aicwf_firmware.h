/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _AICWF_FIRMWARE_H_
#define _AICWF_FIRMWARE_H_

#include <linux/errno.h>
#include <linux/firmware.h>
#include <linux/kernel.h>
#include <linux/string.h>
#include <linux/vmalloc.h>

/*
 * Use the firmware loader for standard install paths. Unlike filp_open(), it
 * resolves files in the init namespace, independent of the USB worker's fs.
 * Keep the chipset subdirectory in the name. Nonstandard paths retain the
 * caller's legacy path handling (e.g. Android /vendor/etc/firmware).
 */
static inline const char *aicwf_firmware_name(const char *path)
{
    static const char lib_prefix[] = "/lib/firmware/";
    static const char usr_prefix[] = "/usr/lib/firmware/";

    if (!strncmp(path, lib_prefix, sizeof(lib_prefix) - 1))
        return path + sizeof(lib_prefix) - 1;
    if (!strncmp(path, usr_prefix, sizeof(usr_prefix) - 1))
        return path + sizeof(usr_prefix) - 1;
    return NULL;
}

/* Return a writable, vfree()-owned copy, as required by existing callers. */
static inline int aicwf_request_firmware_copy(u32 **buf, const char *name,
                                            struct device *dev)
{
    const struct firmware *fw;
    void *copy;
    int ret;

    *buf = NULL;
    ret = request_firmware(&fw, name, dev);
    if (ret) {
        pr_err("aic8800: request_firmware(%s) failed: %d\n", name, ret);
        return ret;
    }

    if (!fw->size) {
        ret = -EINVAL;
        goto release;
    }
    if (fw->size > INT_MAX) {
        ret = -EFBIG;
        goto release;
    }

    copy = vmalloc(fw->size);
    if (!copy) {
        ret = -ENOMEM;
        goto release;
    }
    memcpy(copy, fw->data, fw->size);
    *buf = copy;
    ret = fw->size;
    pr_info("aic8800: loaded firmware %s (%d bytes)\n", name, ret);

release:
    release_firmware(fw);
    return ret;
}

#endif /* _AICWF_FIRMWARE_H_ */
