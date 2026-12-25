#!/usr/bin/env bash
# Root-safe Static Gateway ARP helper for Ronan Shell (ARP Guard lite).
set -euo pipefail

export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

die() {
    echo "arp_guard: $*" >&2
    exit 1
}

validate_iface() {
    local iface="$1"
    [[ "$iface" =~ ^[a-zA-Z0-9._-]+$ ]] || die "Invalid interface name: $iface"
    [[ "$iface" != "lo" && "$iface" != "ifb0" ]] || die "Refusing interface: $iface"
    [[ -d "/sys/class/net/$iface" ]] || die "Interface not found: $iface"
}

validate_ipv4() {
    local ip="$1"
    [[ "$ip" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || die "Invalid IPv4 address: $ip"
    local IFS='.'
    read -r o1 o2 o3 o4 <<<"$ip"
    for o in "$o1" "$o2" "$o3" "$o4"; do
        ((o >= 0 && o <= 255)) || die "Invalid IPv4 octet: $ip"
    done
}

validate_mac() {
    local mac="${1,,}"
    [[ "$mac" =~ ^([0-9a-f]{2}:){5}[0-9a-f]{2}$ ]] || die "Invalid MAC address: $mac"
    [[ "$mac" != "00:00:00:00:00:00" && "$mac" != "ff:ff:ff:ff:ff:ff" ]] || die "Disallowed MAC address: $mac"
}

main() {
    local action="${1:-}"
    case "$action" in
        lock)
            [[ $# -eq 4 ]] || die "Usage: $0 lock <iface> <gateway_ip> <gateway_mac>"
            validate_iface "$2"
            validate_ipv4 "$3"
            validate_mac "$4"
            ip neigh replace "$3" lladdr "${4,,}" nud permanent dev "$2"
            ;;
        unlock)
            [[ $# -eq 3 ]] || die "Usage: $0 unlock <iface> <gateway_ip>"
            validate_iface "$2"
            validate_ipv4 "$3"
            ip neigh del "$3" dev "$2" 2>/dev/null || true
            ;;
        *)
            die "Unknown action: $action"
            ;;
    esac
}

main "$@"
