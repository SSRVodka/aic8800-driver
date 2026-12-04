# AIC8800 USB Driver (UGREEN-CM763, AX900) For linux

## Build

```sh
make -C drivers/aic8800 -j"$(nproc)"
```

Other versions of kernel:

```sh
make -C drivers/aic8800 KVER=7.3.4-arch1-2 -j4
```

## Regression checks

```sh
JOBS=4 tools/check-kernel-build.sh

JOBS=4 tools/check-kernel-build.sh /path/to/kernel-7.2/build /path/to/kernel-7.3/build
```

## Install and reload

```sh
sudo make -C drivers/aic8800 install
sudo modprobe -r aic8800_fdrv aic_load_fw
sudo modprobe aic8800_fdrv
```

## Update Log

- 7.1: `net_device` → `wireless_dev`; 802.11 frame layout managements;

- 7.2: `rx_addr`; `strcpy` -> `memcpy`;

- 7.3:
 
    - `mgmt_tx`, `remain_on_channel`: `u64 *cookie` output -> `u64 cookie` input;
    
    - `probe_client` -> `probe_peer`;
    
    - `cfg80211_probe_status`: `link_id`;

    - use `request_firmware()` API

## References

[Linux Drivers](https://docs.kernel.org/process/stable-api-nonsense.html), 
[cookie semantics](https://git.zx2c4.com/linux-rng/commit/?id=914781c72813989b512609a51f8abb68417f722d), 
[probe_peer updates](https://git.zx2c4.com/linux-rng/commit/include/net/cfg80211.h?id=4ab9b637b94a3821acfcd6d6037dffe33669245a).

