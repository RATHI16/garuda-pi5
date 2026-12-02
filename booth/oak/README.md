# Booth yaw-tracking with the OAK-D Pro (instead of the AR0234)

Same booth demo as `booth/` (Hailo-10H tracker + `booth_yaw_bridge.py` → CA70 PX4 over Ethernet MAVLink),
but the picture comes from a Luxonis **OAK-D Pro FF** using Bhanu's Chennai OAK kit.
Flown successfully: OFFBOARD heading-hold yaw tracking + H.265 video in QGroundControl.

> These files were written from the exact procedure that worked on the booth Pi.
> To compare with the Pi:  `cat /etc/systemd/system/garuda-oak.service /etc/systemd/system/garuda-mono.service.d/oak.conf ~/booth/garuda-mono.env`

## What is NOT in this repo
- Bhanu's OAK kit: tag **v2026.11.26-oak.3** of https://github.com/bhanuprakashjh/garuda-pi5
  (`git archive --prefix=chennai-oak/ -o chennai-oak-v2026.11.26-oak.3.zip v2026.11.26-oak.3`)
- DepthAI wheel (89 MB). Download on any PC with internet:
  `pip download depthai==3.12.1 --platform manylinux_2_28_aarch64 --python-version 313 --only-binary=:all: --no-deps -d wheels`

## Hardware
- OAK-D Pro on a **blue USB 3 port** (`lsusb -t` must show 5000M). Plug/unplug cameras only with power off.
- Pi 5: **27 W supply + fan**. `vcgencmd get_throttled` must stay `0x0`
  (0x50000 = under-voltage happened; 0xd0008 = also hot right now).

## Steps  ([Win] = laptop PowerShell, [Pi] = `ssh garuda@10.43.0.1`)
1. [Win] `scp chennai-oak-v2026.11.26-oak.3.zip wheels\depthai-3.12.1-*.whl garuda@10.43.0.1:~`
2. [Pi]
   ```
   cd ~ && unzip -q chennai-oak-v2026.11.26-oak.3.zip
   cd ~/chennai-oak && sha256sum -c SHA256SUMS | grep -v ': OK$'; echo CHECK_DONE
   python3 -m venv --system-site-packages ~/.venvs/oak-bringup-3.12.1
   ~/.venvs/oak-bringup-3.12.1/bin/pip install --no-index ~/depthai-3.12.1-*.whl
   ~/.venvs/oak-bringup-3.12.1/bin/python -c 'import depthai; print(depthai.__version__)'   # 3.12.1
   ```
3. [Pi] for video to QGC (needs internet once):
   `sudo apt-get install -y gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad`
4. [Pi] switch to OAK (laptop IP from `ipconfig`, the hotspot address 10.43.0.x):
   ```
   bash ~/booth/oak/oak_setup.sh --video 10.43.0.178
   ```
   First run installs the USB rules → replug OAK, log out/in, run it again.
5. [Win] QGC → Application Settings → Video → **UDP h.265 Video Stream**, URL `0.0.0.0:5600`.
   Once (PowerShell as admin):
   `New-NetFirewallRule -DisplayName "QGC video UDP 5600" -Direction Inbound -Protocol UDP -LocalPort 5600 -Action Allow`
6. Fly exactly as before: GARUDA_DEMO.bat → 1 dry → 2 live (see `booth/README.md`).

Back to the AR0234: `bash ~/booth/oak/oak_setup.sh --back`, then power off, plug the CSI camera, power on.

## Files
| file | goes to |
|---|---|
| `garuda-oak.service` | `/etc/systemd/system/` – runs kit `preview.py` on port 8096 (camera owner, host stereo) |
| `garuda-mono-oak.conf` | `/etc/systemd/system/garuda-mono.service.d/oak.conf` – tracker starts after the OAK |
| `oak_setup.sh` | installs the above, sets `GARUDA_MONO_CAM=oak OAK_BOX=1 OAK_PAIR=0 SKIP_DEPTH=1` (backup `garuda-mono.env.ar0234`) |
| `OAK_Chennai_Validation_Steps.txt` | full order: tracking → depth check → calibration → Basalt VIO |

## If something fails
- **OFFBOARD refused**: only ONE bridge may run (`booth_fly.sh stop`, check `ps aux | grep booth_yaw`);
  QGC/`listener estimator_status` eph must be < COM_POS_FS_EPH (5 m) – reboot FC on a textured floor.
- **garuda-oak crash-loops "gst-launch-1.0 not installed"**: step 3, or run `oak_setup.sh` without `--video`.
- **No video in QGC**: laptop IP changed → re-run step 4 with the new IP; firewall rule; QGC URL 0.0.0.0:5600.
- **Camera busy**: only one program may own the OAK (stop manual `preview.py` runs).
- **Pi resets / throttles**: supply + fan (get_throttled above).

## Depth badge: VALIDATED only after a passing tape check (optional)
`patch_depth_badge.py` lets the tracker's STEREO DEPTH badge read **VALIDATED ±N cm**, but only when
`hosts/pi5/demo/depth_validation.json` exists for the camera's current calibration id **and** the reading
is inside the tape-checked range. Otherwise it stays UNVALIDATED (unchanged behaviour).
`make_depth_validation.py` writes that file only if a held-out `bench/oak_tape.py` validation set passes
your tolerance (chosen before measuring). `--remove` deletes it. `patch_depth_badge.py ROOT --revert` undoes the patch.
Tested on a copy: existing view tests 39/39 pass; pass/fail/other-calibration/out-of-range cases checked.
