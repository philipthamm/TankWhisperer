#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo "Usage: $0 [--act-led] [--wifi-interface INTERFACE]"
}

act_led=false
wifi_interface=
while (( $# )); do
    case "$1" in
        --act-led) act_led=true; shift ;;
        --wifi-interface)
            (( $# >= 2 )) || { usage >&2; exit 2; }
            wifi_interface=$2
            [[ $wifi_interface =~ ^[[:alnum:]_][[:alnum:]_.-]{0,14}$ ]] || {
                echo "Invalid WLAN interface name." >&2
                exit 2
            }
            shift 2
            ;;
        -h|--help) usage; exit 0 ;;
        *) usage >&2; exit 2 ;;
    esac
done
if ! $act_led && [[ -z $wifi_interface ]]; then
    usage >&2
    exit 2
fi
[[ $EUID -eq 0 ]] || { echo "Run the hardware setup as root." >&2; exit 1; }

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
if $act_led; then
    systemctl cat tankwhisperer.service >/dev/null
    command -v ip >/dev/null || { echo "The ACT LED monitor requires iproute2." >&2; exit 1; }
    if ! grep -Eq '(^|[[:space:]])\[?timer\]?([[:space:]]|$)' /sys/class/leds/ACT/trigger ||
       ! grep -Eq '(^|[[:space:]])\[?mmc0\]?([[:space:]]|$)' /sys/class/leds/ACT/trigger; then
        echo "Expected a Raspberry Pi ACT LED with the timer and mmc0 triggers." >&2
        exit 1
    fi
fi
if [[ -n $wifi_interface ]]; then
    wifi_profile=$(nmcli --wait 5 -g GENERAL.CON-UUID device show "$wifi_interface")
    usb_path=$(readlink -f "/sys/class/net/$wifi_interface/device" || true)
    usb_interface=${usb_path##*/}
    if [[ ! $wifi_profile =~ ^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$ ]] ||
       [[ $(readlink -f "$usb_path/driver" || true) != /sys/bus/usb/drivers/rtl8192cu ]] ||
       [[ ! $usb_interface =~ ^[0-9]+-[0-9]+(\.[0-9]+)*:[0-9]+\.[0-9]+$ ]]; then
        echo "Connect an rtl8192cu USB adapter to Wi-Fi through NetworkManager before setting up recovery." >&2
        exit 1
    fi
    usb_vendor=$(<"$usb_path/../idVendor")
    usb_product=$(<"$usb_path/../idProduct")
    [[ $usb_vendor =~ ^[0-9a-f]{4}$ && $usb_product =~ ^[0-9a-f]{4}$ ]] || {
        echo "Could not identify the WLAN USB adapter." >&2
        exit 1
    }
fi

if $act_led; then
    led_helper=$(mktemp /usr/local/sbin/.tankwhisperer-act-led.XXXXXX)
    trap 'rm -f -- "$led_helper"' EXIT
    install -m 0755 "$source_dir/scripts/act-led.sh" "$led_helper"
    mv -fT -- "$led_helper" /usr/local/sbin/tankwhisperer-act-led
    trap - EXIT
    install -m 0644 "$source_dir/deploy/tankwhisperer-act-led.service" /etc/systemd/system/
fi
if [[ -n $wifi_interface ]]; then
    # Stage in the destination directories so running timer jobs see complete files.
    config=$(mktemp /etc/.tankwhisperer-wifi-recover.XXXXXX)
    helper=$(mktemp /usr/local/sbin/.tankwhisperer-wifi-recover.XXXXXX)
    trap 'rm -f -- "$config" "$helper"' EXIT
    printf 'WIFI_INTERFACE=%s\nWIFI_PROFILE=%s\nUSB_INTERFACE=%s\nUSB_VENDOR=%s\nUSB_PRODUCT=%s\n' \
        "$wifi_interface" "$wifi_profile" "$usb_interface" "$usb_vendor" "$usb_product" > "$config"
    install -m 0755 "$source_dir/scripts/wifi-recover.sh" "$helper"
    mv -fT -- "$config" /etc/tankwhisperer-wifi-recover.conf
    mv -fT -- "$helper" /usr/local/sbin/tankwhisperer-wifi-recover
    install -m 0644 "$source_dir/deploy/"tankwhisperer-wifi-recover.{service,timer} /etc/systemd/system/
fi

systemctl daemon-reload
if $act_led; then
    systemctl enable tankwhisperer-act-led.service
    if systemctl is-active --quiet tankwhisperer.service; then
        systemctl restart tankwhisperer-act-led.service
    fi
fi
if [[ -n $wifi_interface ]]; then
    systemctl enable --now tankwhisperer-wifi-recover.timer
fi
