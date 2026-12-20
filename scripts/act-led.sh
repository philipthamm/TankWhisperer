#!/bin/sh
set -eu

sysfs=/sys
led=$sysfs/class/leds/ACT
maximum=$(cat "$led/max_brightness")

network_ready() {
    addresses=$(ip -o addr show up scope global) || return 1
    while read -r _ interface family _ details; do
        case "$family" in
            inet|inet6) ;;
            *) continue ;;
        esac
        case " $details " in
            *" tentative "*|*" dadfailed "*) continue ;;
        esac

        device=$sysfs/class/net/${interface%%@*}
        if [ -d "$device/device" ] &&
           IFS= read -r state 2>/dev/null < "$device/operstate" &&
           [ "$state" = up ]; then
            return 0
        fi
    done <<EOF_ADDRESSES
$addresses
EOF_ADDRESSES
    return 1
}

mode=
while :; do
    if network_ready; then
        if [ "$mode" != connected ]; then
            printf '%s\n' timer > "$led/trigger"
            printf '%s\n' 500 > "$led/delay_on"
            printf '%s\n' 500 > "$led/delay_off"
            mode=connected
        fi
        sleep 2
    else
        if [ "$mode" != disconnected ]; then
            printf '%s\n' none > "$led/trigger"
            mode=disconnected
        fi
        for pause in 0.1 0.1 0.5; do
            printf '%s\n' "$maximum" > "$led/brightness"
            sleep 0.1
            printf '%s\n' 0 > "$led/brightness"
            sleep "$pause"
        done
    fi
done
