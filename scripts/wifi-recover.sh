#!/bin/sh
set -eu
export LC_ALL=C

: "${WIFI_INTERFACE:?}" "${WIFI_PROFILE:?}" "${USB_INTERFACE:?}"
: "${USB_VENDOR:?}" "${USB_PRODUCT:?}" "${RUNTIME_DIRECTORY:?}"

sysfs=/sys
uptime_path=/proc/uptime
driver=$sysfs/bus/usb/drivers/rtl8192cu
down_file=$RUNTIME_DIRECTORY/down_since
reset_file=$RUNTIME_DIRECTORY/last_reset

device_state() {
    nmcli --wait 5 -g GENERAL.STATE device show "$WIFI_INTERFACE" 2>/dev/null || true
}

reset_adapter() {
    usb_address="$sysfs/bus/usb/devices/${USB_INTERFACE%:*}"
    usb_driver="$sysfs/bus/usb/devices/$USB_INTERFACE/driver"
    net_device="$sysfs/class/net/$WIFI_INTERFACE/device"

    if [ "$(cat "$usb_address/idVendor" 2>/dev/null || true)" != "$USB_VENDOR" ] ||
       [ "$(cat "$usb_address/idProduct" 2>/dev/null || true)" != "$USB_PRODUCT" ] ||
       [ ! -e "$sysfs/bus/usb/devices/$USB_INTERFACE" ] || [ ! -w "$driver/bind" ]; then
        echo "The configured USB WLAN adapter is unavailable for reset."
        return 1
    fi
    if { [ -L "$usb_driver" ] && [ "$(readlink -f "$usb_driver")" != "$driver" ]; } ||
       { [ -e "$net_device" ] && [ "$(basename "$(readlink -f "$net_device")")" != "$USB_INTERFACE" ]; }; then
        echo "The WLAN driver or USB location has changed. Run the hardware setup again."
        return 1
    fi
    case "$(device_state)" in
        100*) return 0 ;;
    esac

    echo "Resetting the rtl8192cu USB interface after a sustained WLAN outage."
    if [ -L "$usb_driver" ]; then
        printf '%s' "$USB_INTERFACE" > "$driver/unbind" || return 1
    fi
    printf '%s' "$USB_INTERFACE" > "$driver/bind" || return 1
    sleep 3
}

radio=$(nmcli --wait 5 radio wifi)
if [ "$radio" != enabled ]; then
    rm -f -- "$down_file" "$reset_file"
    exit 0
fi

state=$(device_state)
case "$state" in
    100*)
        if [ -f "$down_file" ]; then
            echo "WLAN connection recovered."
            rm -f -- "$down_file"
        fi
        exit 0
        ;;
esac

read -r uptime _ < "$uptime_path"
now=${uptime%.*}
if [ ! -f "$down_file" ]; then
    printf '%s\n' "$now" > "$down_file"
    echo "WLAN is offline. Monitoring recovery."
fi
down_since=$(cat "$down_file")
last_reset=0
if [ -f "$reset_file" ]; then
    last_reset=$(cat "$reset_file")
fi

if [ "$((now - down_since))" -ge 120 ] &&
   { [ "$last_reset" -eq 0 ] || [ "$((now - last_reset))" -ge 300 ]; }; then
    printf '%s\n' "$now" > "$reset_file"
    if ! reset_adapter; then
        echo "USB interface reset failed. WLAN recovery will retry."
    fi
    state=$(device_state)
fi

case "$state" in
    10\ *|20\ *|30\ *|120\ *)
        echo "Requesting WLAN connection through NetworkManager."
        if ! nmcli --wait 25 connection up uuid "$WIFI_PROFILE" ifname "$WIFI_INTERFACE"; then
            echo "WLAN connection attempt failed. Recovery will retry."
        fi
        ;;
esac
