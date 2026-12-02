#!/usr/bin/env bash
# Switch the booth tracker to the OAK-D Pro (or back to the CSI camera). Safe to re-run.
#   bash ~/booth/oak/oak_setup.sh                      OAK on, no video to QGC
#   bash ~/booth/oak/oak_setup.sh --video 10.43.0.178  OAK on + H.265 video to that laptop (QGC, UDP 5600)
#   bash ~/booth/oak/oak_setup.sh --back               back to the CSI camera (AR0234 / CM3)
# Needs (see README.md): Bhanu's kit in ~/chennai-oak (tag v2026.11.26-oak.3), DepthAI 3.12.1 venv
# ~/.venvs/oak-bringup-3.12.1, OAK on a BLUE USB 3 port, and for --video: gstreamer1.0-tools/-plugins-base/-good/-bad.
set -u
H=/home/garuda
B=$H/booth
O=$B/oak
ENV=$B/garuda-mono.env
ok()   { echo "  OK   $*"; }
fail() { echo "  FAIL $*"; exit 1; }

if [ "${1:-}" = "--back" ]; then
  sudo systemctl disable --now garuda-oak 2>/dev/null
  sudo rm -f /etc/systemd/system/garuda-mono.service.d/oak.conf
  sudo systemctl daemon-reload
  [ -f "$ENV.ar0234" ] && cp "$ENV.ar0234" "$ENV" && ok "restored $ENV from $ENV.ar0234" \
    || sed -i 's/^GARUDA_MONO_CAM=.*/GARUDA_MONO_CAM=csi/; s/^GARUDA_MONO_OAK_BOX=.*/GARUDA_MONO_OAK_BOX=0/' "$ENV"
  echo "Now: sudo shutdown now, plug the CSI camera back WITH POWER OFF, power on."
  exit 0
fi

VIDEO=""
[ "${1:-}" = "--video" ] && { [ -n "${2:-}" ] || fail "--video needs the laptop IP (ipconfig on the laptop)"; VIDEO="${2}"; }

echo "== 1. Checks"
[ -f "$H/chennai-oak/hosts/pi5/oak/preview.py" ] || fail "kit missing: unzip the OAK kit into ~/chennai-oak"
"$H/.venvs/oak-bringup-3.12.1/bin/python" -c 'import depthai' 2>/dev/null || fail "DepthAI venv missing (README step 2)"
lsusb | grep -q -i "03e7" && ok "OAK on USB" || echo "  WARN OAK not seen in lsusb (blue USB 3 port?)"
if [ -n "$VIDEO" ]; then
  command -v gst-launch-1.0 >/dev/null || fail "gst-launch-1.0 missing: sudo apt-get install gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad"
  ok "GStreamer present"
fi

echo "== 2. USB rules"
if [ ! -f /etc/udev/rules.d/80-garuda-oak.rules ]; then
  sudo groupadd -f garuda
  sudo install -m 0644 "$H/chennai-oak/hosts/pi5/oak/80-garuda-oak.rules" /etc/udev/rules.d/80-garuda-oak.rules
  sudo usermod -aG garuda garuda
  sudo udevadm control --reload-rules
  echo "  INFO rules installed: replug the OAK and log in again, then re-run this script"
fi
ok "udev rules present"

echo "== 3. Services"
sed -i 's/\r$//' "$O"/*.service "$O"/*.conf 2>/dev/null
sudo install -m 0644 "$O/garuda-oak.service" /etc/systemd/system/garuda-oak.service
if [ -n "$VIDEO" ]; then
  sudo sed -i "s|--map-interval-ms 500\$|--map-interval-ms 500 --video-codec h265 --video-host $VIDEO --video-port 5600|" /etc/systemd/system/garuda-oak.service
  ok "H.265 video to $VIDEO:5600"
fi
sudo mkdir -p /etc/systemd/system/garuda-mono.service.d
sudo install -m 0644 "$O/garuda-mono-oak.conf" /etc/systemd/system/garuda-mono.service.d/oak.conf

echo "== 4. Tracker settings -> OAK"
[ -f "$ENV.ar0234" ] || cp "$ENV" "$ENV.ar0234"
sed -i 's/^GARUDA_MONO_CAM=.*/GARUDA_MONO_CAM=oak/; s/^GARUDA_MONO_OAK_BOX=.*/GARUDA_MONO_OAK_BOX=1/; s/^GARUDA_MONO_OAK_PAIR=.*/GARUDA_MONO_OAK_PAIR=0/; s/^GARUDA_MONO_SKIP_DEPTH=.*/GARUDA_MONO_SKIP_DEPTH=1/' "$ENV"
grep -q '^GARUDA_MONO_CAM=oak' "$ENV" || fail "could not set GARUDA_MONO_CAM=oak in $ENV"
ok "$ENV set to OAK (CSI copy kept as $ENV.ar0234)"

echo "== 5. Start"
sudo systemctl daemon-reload
sudo systemctl enable garuda-oak >/dev/null 2>&1
sudo systemctl restart garuda-oak
sleep 8
systemctl is-active --quiet garuda-oak && ok "garuda-oak running" || { journalctl -u garuda-oak -n 25 --no-pager; fail "garuda-oak not running"; }
sudo systemctl restart garuda-mono
for i in $(seq 1 30); do [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8098/demo)" = 200 ] && break; sleep 2; done
[ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8098/demo)" = 200 ] && ok "tracker answering on 8098" \
  || echo "  WARN tracker page not answering yet: tail -30 ~/mono.log"
echo
echo "RESULT: OAK ACTIVE. Picture: http://10.43.0.1:8096/   Tracker: http://10.43.0.1:8098/demo"
[ -n "$VIDEO" ] && echo "QGC: Application Settings > Video > UDP h.265 Video Stream, URL 0.0.0.0:5600"
echo "Check power/heat: vcgencmd get_throttled  (must stay 0x0; use a fan + 27 W supply)"
