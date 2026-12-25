#!/usr/bin/env bash
# Root-safe Linux tc (HTB + ifb0 ingress + fq_codel) bandwidth shaping helper for Ronan Shell.
set -euo pipefail

export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

die() {
    echo "tc_limiter: $*" >&2
    exit 1
}

validate_iface() {
    local iface="$1"
    [[ "$iface" =~ ^[a-zA-Z0-9._-]+$ ]] || die "Invalid interface name: $iface"
    [[ "$iface" != "lo" && "$iface" != "ifb0" ]] || die "Refusing to shape loopback/ifb interface: $iface"
    [[ -d "/sys/class/net/$iface" ]] || die "Interface not found: $iface"
}

validate_int() {
    local val="$1"
    [[ "$val" =~ ^[0-9]+$ ]] || die "Expected non-negative integer rate (kbps), got: $val"
}

validate_ipv4() {
    local ip="$1"
    [[ "$ip" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || die "Invalid IPv4 address: $ip"
    local IFS='.'
    read -r o1 o2 o3 o4 <<<"$ip"
    for o in "$o1" "$o2" "$o3" "$o4"; do
        ((o >= 0 && o <= 255)) || die "Invalid IPv4 octet in: $ip"
    done
}

clear_qdiscs() {
    local iface="$1"
    tc qdisc del dev "$iface" root 2>/dev/null || true
    tc qdisc del dev "$iface" ingress 2>/dev/null || true
    tc qdisc del dev ifb0 root 2>/dev/null || true
}

setup_ifb_ingress() {
    local iface="$1"
    modprobe ifb numifbs=1
    ip link set dev ifb0 up
    tc qdisc add dev "$iface" handle ffff: ingress
    tc filter add dev "$iface" parent ffff: protocol ip u32 match u32 0 0 action mirred egress redirect dev ifb0
}

cmd_set_local() {
    local iface="$1"
    local down_kbps="$2"
    local up_kbps="$3"

    validate_iface "$iface"
    validate_int "$down_kbps"
    validate_int "$up_kbps"

    clear_qdiscs "$iface"

    if (( up_kbps > 0 )); then
        tc qdisc add dev "$iface" root handle 1: htb default 10
        tc class add dev "$iface" parent 1: classid 1:10 htb rate "${up_kbps}kbit" ceil "${up_kbps}kbit"
        tc qdisc add dev "$iface" parent 1:10 handle 10: fq_codel
    fi

    if (( down_kbps > 0 )); then
        setup_ifb_ingress "$iface"
        tc qdisc add dev ifb0 root handle 2: htb default 10
        tc class add dev ifb0 parent 2: classid 2:10 htb rate "${down_kbps}kbit" ceil "${down_kbps}kbit"
        tc qdisc add dev ifb0 parent 2:10 handle 20: fq_codel
    fi
}

cmd_set_hotspot() {
    local iface="$1"
    shift
    validate_iface "$iface"

    clear_qdiscs "$iface"

    local -a ips=()
    local -a downs=()
    local -a ups=()
    local has_down=0
    local has_up=0

    for spec in "$@"; do
        [[ -z "$spec" ]] && continue
        local ip down up
        IFS=':' read -r ip down up <<<"$spec" || die "Invalid client spec: $spec"
        [[ -n "${ip:-}" && -n "${down:-}" && -n "${up:-}" ]] || die "Invalid client spec: $spec"
        validate_ipv4 "$ip"
        validate_int "$down"
        validate_int "$up"
        if (( down > 0 || up > 0 )); then
            ips+=("$ip")
            downs+=("$down")
            ups+=("$up")
            (( down > 0 )) && has_down=1
            (( up > 0 )) && has_up=1
        fi
    done

    if (( ${#ips[@]} == 0 )); then
        return 0
    fi

    # Egress on AP interface = Download to connected client (match dst IP)
    if (( has_down == 1 )); then
        tc qdisc add dev "$iface" root handle 1: htb default 999
        tc class add dev "$iface" parent 1: classid 1:999 htb rate 1000mbit ceil 1000mbit
        tc qdisc add dev "$iface" parent 1:999 handle 999: fq_codel

        local cid=10
        for i in "${!ips[@]}"; do
            local d="${downs[$i]}"
            if (( d > 0 )); then
                (( cid < 999 )) || die "Too many client rules"
                tc class add dev "$iface" parent 1: classid "1:$cid" htb rate "${d}kbit" ceil "${d}kbit"
                tc qdisc add dev "$iface" parent "1:$cid" handle "${cid}:" fq_codel
                tc filter add dev "$iface" protocol ip parent 1: prio 1 u32 match ip dst "${ips[$i]}/32" flowid "1:$cid"
                cid=$((cid + 1))
            fi
        done
    fi

    # Ingress on AP interface (via ifb0) = Upload from connected client (match src IP)
    if (( has_up == 1 )); then
        setup_ifb_ingress "$iface"
        tc qdisc add dev ifb0 root handle 2: htb default 999
        tc class add dev ifb0 parent 2: classid 2:999 htb rate 1000mbit ceil 1000mbit
        tc qdisc add dev ifb0 parent 2:999 handle 999: fq_codel

        local cid=10
        for i in "${!ips[@]}"; do
            local u="${ups[$i]}"
            if (( u > 0 )); then
                (( cid < 999 )) || die "Too many client rules"
                tc class add dev ifb0 parent 2: classid "2:$cid" htb rate "${u}kbit" ceil "${u}kbit"
                tc qdisc add dev ifb0 parent "2:$cid" handle "${cid}:" fq_codel
                tc filter add dev ifb0 protocol ip parent 2: prio 1 u32 match ip src "${ips[$i]}/32" flowid "2:$cid"
                cid=$((cid + 1))
            fi
        done
    fi
}

main() {
    local action="${1:-}"
    case "$action" in
        clear)
            [[ $# -eq 2 ]] || die "Usage: $0 clear <iface>"
            validate_iface "$2"
            clear_qdiscs "$2"
            ;;
        set-local)
            [[ $# -eq 4 ]] || die "Usage: $0 set-local <iface> <down_kbps> <up_kbps>"
            cmd_set_local "$2" "$3" "$4"
            ;;
        set-hotspot)
            [[ $# -ge 2 ]] || die "Usage: $0 set-hotspot <iface> [ip:down_kbps:up_kbps ...]"
            local iface="$2"
            shift 2
            cmd_set_hotspot "$iface" "$@"
            ;;
        *)
            die "Unknown action: $action"
            ;;
    esac
}

main "$@"

