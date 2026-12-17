#!/usr/bin/python3
"""Sync Kali Linux Distrobox GUI & CLI tools into a true multi-level XDG menu."""
import argparse
import glob
import os
import re
import shlex
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

SCRIPTS_DIR = os.path.expanduser("~/.config/ronan-shell/scripts")
ASSETS_DIR = os.path.expanduser("~/.config/ronan-shell/assets")
KALI_RUN = os.path.join(SCRIPTS_DIR, "kali-run.sh")
KALI_LOGO = os.path.join(ASSETS_DIR, "kali-logo.svg")

APPS_DIR = os.path.expanduser("~/.local/share/applications")
DIRS_DIR = os.path.expanduser("~/.local/share/desktop-directories")
MENU_DIR = os.path.expanduser("~/.config/menus/applications-merged")
ICON_CACHE_DIR = os.path.expanduser("~/.local/share/icons/kali-db-icons")
MENU_FILE = os.path.join(MENU_DIR, "kali-db.menu")

KALI_OFFICIAL_MENU_XML = "/etc/xdg/menus/applications-merged/kali-applications.menu"
KALI_OFFICIAL_DIRS = "/usr/share/desktop-directories"

CATEGORIES = [
    ("01-info-gathering", "01 - Information Gathering", "network-workgroup"),
    ("02-vulnerability-analysis", "02 - Vulnerability Analysis", "security-medium"),
    ("03-webapp-analysis", "03 - Web Application Analysis", "applications-internet"),
    ("04-database-assessment", "04 - Database Assessment", "server-database"),
    ("05-password-attacks", "05 - Password Attacks", "dialog-password"),
    ("06-wireless-attacks", "06 - Wireless Attacks", "network-wireless"),
    ("07-reverse-engineering", "07 - Reverse Engineering", "applications-engineering"),
    ("08-exploitation-tools", "08 - Exploitation Tools", "security-low"),
    ("09-sniffing-spoofing", "09 - Sniffing & Spoofing", "network-wired"),
    ("10-post-exploitation", "10 - Post Exploitation", "utilities-terminal"),
    ("11-forensics", "11 - Forensics", "edit-find"),
    ("12-reporting-tools", "12 - Reporting Tools", "x-office-document"),
    ("13-social-engineering-tools", "13 - Social Engineering Tools", "system-users"),
    ("14-system-services", "14 - System Services", "preferences-system"),
    ("15-extra-tools", "15 - Extra Kali Tools", "applications-other"),
]

# Official Kali Linux multi-level subcategory tree & classification keywords
SUBCATEGORIES = {
    "01-info-gathering": [
        ("01-01-dns-analysis", "DNS Analysis", "network-server", ("dnsenum", "dnsmap", "dnsrecon", "dnstracer", "dnswalk", "dns-rebind", "sublist3r", "fierce", "whois", "dig")),
        ("01-02-identify-live-hosts", "Live Host Identification", "network-wired", ("netdiscover", "arp-scan", "arping", "fping", "hping", "nbtscan", "alive6", "smurf6", "fantaip", "ike-scan", "live host")),
        ("01-03-ids-ips-identification", "IDS/IPS Identification", "security-high", ("wafw00f", "lbd", "fragrouter", "ftest", "ids", "ips", "firewall")),
        ("01-04-network-scanners", "Network & Port Scanners", "network-workgroup", ("nmap", "zenmap", "masscan", "unicornscan", "sctpscan", "amap", "port scan")),
        ("01-05-osint-analysis", "OSINT Analysis", "edit-find", ("osint", "maltego", "recon-ng", "recon-cli", "recon-web", "theharvester", "amass", "spiderfoot", "photon", "shodan", "metagoofil", "restfulharvest")),
        ("01-08-route-analysis", "Route Analysis", "network-transmit-receive", ("traceroute", "tcptraceroute", "0trace", "netmask", "intrace", "irpas", "hsrp", "atk6-", "cdp")),
        ("01-09-smb-analysis", "SMB Analysis", "folder-remote", ("enum4linux", "smbclient", "smbmap", "rpcclient", "nbtscan", "crackmapexec", "netexec", "smb")),
        ("01-10-smtp-analysis", "SMTP Analysis", "mail-send", ("smtp", "swaks", "vrfy", "sendmail")),
        ("01-11-snmp-analysis", "SNMP Analysis", "preferences-system-network", ("snmp", "braa", "onesixtyone", "snmpcheck")),
        ("01-12-ssl-analysis", "SSL Analysis", "security-medium", ("sslscan", "sslyze", "sslstrip", "sslsplit", "sslsniff", "tlssled", "thc-ssl-dos")),
    ],
    "02-vulnerability-analysis": [
        ("02-01-cisco-tools", "Cisco Tools", "network-wired", ("cisco", "copy-router", "merge-router", "cge.pl", "yersinia")),
        ("02-02-fuzzing-tools", "Fuzzing Tools", "applications-development", ("ffuf", "wfuzz", "spike", "sfuzz", "radamsa", "zzuf", "boofuzz", "dotdotpwn", "generic_send", "generic_chunked", "generic_listen", "fuzzing")),
        ("02-03-voip-tools", "VoIP Tools", "audio-headset", ("voip", "sipvicious", "svmap", "svcrack", "svwar", "svreport", "svcrash", "inviteflood", "ohrwurm", "protos-sip", "iaxflood")),
        ("02-04-vuln-scanners", "Vulnerability Scanners", "security-medium", ("nikto", "nuclei", "openvas", "gvm", "lynis", "unix-privesc", "linpeas", "legion", "davtest", "wapiti", "skipfish", "vulnerability scanner")),
    ],
    "03-webapp-analysis": [
        ("03-01-cms-identification", "CMS & Framework Identification", "applications-internet", ("wpscan", "joomscan", "droopescan", "whatweb", "wappalyzer", "wordpress", "drupal", "joomla")),
        ("03-02-web-crawlers", "Web Crawlers & Directory Bruteforce", "folder-saved-search", ("dirb", "dirbuster", "gobuster", "feroxbuster", "dirsearch", "cadaver", "davtest", "httrack", "cutycapt", "eyewitness", "apache-users", "urlcrazy")),
        ("03-03-web-vulnerability-scanners", "Web Vulnerability Scanners", "security-high", ("nikto", "wapiti", "skipfish", "commix", "uniscan", "arachni", "dotdotpwn", "web vulnerability")),
        ("03-04-web-application-proxies", "Web Application Proxies", "preferences-system-network", ("burpsuite", "zaproxy", "mitmproxy", "mitmdump", "mitmweb", "paros", "webscarab", "proxy")),
        ("03-05-web-shells", "Web Shells & Fuzzers", "utilities-terminal", ("wfuzz", "ffuf", "webshell", "weevely", "laudanum")),
    ],
    "04-database-assessment": [
        ("04-01-sql-assessment", "SQL Injection & Auditing", "server-database", ("sqlmap", "sqlninja", "bbqsql", "jsql", "oscanner", "sidguess", "tnscmd", "hexorbase", "sql injection")),
        ("04-02-database-tools", "Database Clients & Tools", "drive-harddisk", ("mysql", "mssql", "psql", "postgres", "sqlite", "mdb-", "dbeaver", "database")),
    ],
    "05-password-attacks": [
        ("05-01-online-attacks", "Online Attacks", "network-transmit-receive", ("hydra", "xhydra", "dpl4hydra", "medusa", "ncrack", "patator", "crowbar", "thc-pptp", "brutespray")),
        ("05-02-offline-attacks", "Offline Attacks", "dialog-password", ("john", "johnny", "hashcat", "ophcrack", "rainbow", "fcrackzip", "pdfcrack", "samdump", "chntpw", "cmospwd", "hashid", "hash-identifier", "bkhive", "truecrack", "creddump", "psk-crack")),
        ("05-03-passing-the-hash", "Passing the Hash", "security-low", ("pth-", "impacket", "evil-winrm", "responder", "mimikatz", "pass-the-hash", "kerberoast")),
        ("05-04-password-profiling-wordlists", "Wordlists & Profiling", "text-x-generic", ("crunch", "cewl", "cupp", "rsmangler", "pipal", "wordlist", "rockyou", "seclist", "statsprocessor", "maskgen", "maskprocessor", "gendict")),
    ],
    "06-wireless-attacks": [
        ("06-01-wireless-tools", "802.11 Wireless Tools", "network-wireless", ("aircrack", "airodump", "aireplay", "airmon", "airbase", "wifite", "reaver", "bully", "pixiewps", "kismet", "fern", "mdk3", "mdk4", "cowpatty", "asleap", "eapmd5pass", "hostapd", "hcxdump", "hcxpcap", "wifiphisher", "802.11")),
        ("06-02-bluetooth-tools", "Bluetooth Tools", "bluetooth", ("bluetooth", "btscanner", "bluelog", "blueranger", "bluesnarfer", "spooftooph", "redfang", "ubertooth", "fang")),
        ("06-03-rfid-nfc-tools", "RFID & NFC Tools", "auth-sim-locked", ("nfc", "rfid", "mfcuk", "mfoc", "mfterm", "proxmark")),
        ("06-04-sdr-tools", "Software Defined Radio", "radio", ("rtl_", "gqrx", "hackrf", "gnuradio", "kalibrate", "multimon", "chirp", "sdr")),
    ],
    "07-reverse-engineering": [
        ("07-01-decompilers-disassemblers", "Decompilers & Disassemblers", "applications-engineering", ("ghidra", "radare2", "r2", "rizin", "cutter", "rz-cutter", "objdump", "decompiler", "bytecode-viewer", "retdec", "imhex")),
        ("07-02-debuggers-instrumentation", "Debuggers & Dynamic Instrumentation", "system-run", ("gdb", "edb", "ollydbg", "x64dbg", "ltrace", "strace", "frida", "objection", "checksec")),
        ("07-03-mobile-java-re", "Android & Java Reversing", "phone", ("apktool", "jadx", "d2j-", "dex-tools", "smali", "baksmali", "android", "dex2jar")),
        ("07-04-binary-firmware-packing", "Firmware, Packing & Binary Analysis", "drive-harddisk", ("binwalk", "upx", "patchelf", "readelf", "readpe", "rabin", "sigfind", "hexedit", "yara", "strings")),
        ("07-05-exploit-dev-scripting", "Exploit Dev & Reversing Scripts", "text-x-python", ("pwntools", "ropgadget", "ropper", "nasm", "capstone", "keystone", "unicorn")),
    ],
    "08-exploitation-tools": [
        ("08-01-exploitation-frameworks", "Exploitation Frameworks", "security-low", ("msf", "metasploit", "armitage", "searchsploit", "exploitdb", "beef", "routersploit", "sliver", "empire", "starkiller", "teamserver")),
        ("08-02-network-exploits", "Network & Local Exploits", "network-error", ("commix", "citrix", "ntlm", "sqlmapapi", "exploit")),
        ("08-03-fuzzing-payloads", "Fuzzing & Payloads", "applications-development", ("payload", "shellcode", "exe2", "vba", "jsobfu", "cymothoa")),
    ],
    "09-sniffing-spoofing": [
        ("09-01-network-sniffers", "Network Sniffers", "network-wired", ("wireshark", "tshark", "tcpdump", "ngrep", "dsniff", "netsniff", "driftnet", "tcpflow", "ssldump", "darkstat", "bpfc", "ifpps", "tcpreplay", "hex2raw", "hexinject", "packets")),
        ("09-02-spoofing-mitm", "Spoofing & MITM", "security-medium", ("ettercap", "bettercap", "arpspoof", "macchanger", "mitmdump", "mitmweb", "mitmproxy", "responder", "dnschef", "yersinia", "scapy", "dhcpig", "arpwatch", "macof", "sniffjoke", "hamster", "ferret")),
        ("09-03-voip-sniffing", "VoIP & Telephony", "audio-headset", ("voip", "sipp", "enumiax", "voiphopper", "rtpbreak", "rtpinsertsound", "rtpmixsound", "ohrwurm", "protos-sip")),
    ],
    "10-post-exploitation": [
        ("10-01-os-backdoors", "OS Backdoors & C2", "utilities-terminal", ("backdoor", "sliver", "empire", "dbd", "sbd", "veil", "shellter", "cymothoa", "powersploit", "exe2hex")),
        ("10-02-tunneling-exfiltration", "Tunneling & Exfiltration", "network-vpn", ("tunnel", "chisel", "ligolo", "proxychains", "proxytunnel", "iodine", "dns2tcp", "ptunnel", "udptunnel", "miredo", "pwnat", "sslh", "stunnel", "socat", "ncat", "netcat", "cryptcat")),
        ("10-03-web-backdoors", "Web Backdoors", "applications-internet", ("weevely", "webshell", "laudanum", "web backdoor")),
        ("10-04-windows-resources", "Windows Resources & AD", "computer", ("bloodhound", "sharphound", "mimikatz", "impacket", "nishang", "evil-winrm", "creddump")),
    ],
    "11-forensics": [
        ("11-01-digital-forensics", "Digital Forensics", "edit-find", ("autopsy", "sleuthkit", "fls", "mmls", "icat", "ffind", "fsstat", "blkcalc", "blkcat", "blkls", "blkstat", "ifind", "ils", "hfind", "tsk_", "reglookup", "regripper", "galleta", "pasco", "rifiuti", "vinetto", "dumpzilla", "extundelete")),
        ("11-03-forensic-carving-tools", "Forensic Carving & Recovery", "document-open-recent", ("bulk_extractor", "foremost", "scalpel", "magicrescue", "magicsort", "safecopy", "testdisk", "photorec", "binwalk", "recoverjpeg", "scrounge-ntfs", "carv")),
        ("11-04-forensic-imaging-tools", "Forensic Imaging & Hashing", "drive-harddisk", ("ddrescue", "dd_rescue", "dc3dd", "dcfldd", "ewf", "aff", "guymager", "hashdeep", "ssdeep", "md5deep", "7z", "cabextract", "gparted")),
        ("11-05-memory-forensics", "Memory & Malware Analysis", "applications-engineering", ("volatility", "memdump", "yara", "clam", "chkrootkit", "chkwtmp", "rkhunter", "lynis", "readpe", "readpst", "lspst")),
        ("11-08-pdf-forensics-tools", "PDF & Document Forensics", "x-office-document", ("peepdf", "pdfid", "pdf-parser", "exiftool", "exiv2", "missidentify")),
    ],
    "12-reporting-tools": [
        ("12-01-documentation", "Documentation & Notes", "x-office-document", ("cherrytree", "dradis", "faraday", "pipal")),
        ("12-02-evidence-capture", "Evidence & Media Capture", "camera-photo", ("cutycapt", "eyewitness", "recordmydesktop", "geckodriver")),
    ],
    "13-social-engineering-tools": [],
    "14-system-services": [],
    "15-extra-tools": [
        ("15-01-crypto-stego", "Crypto & Steganography", "changes-prevent", ("steghide", "stegsnow", "stegseek", "outguess", "cryptsetup", "openssl")),
        ("15-02-hardware-iot", "Hardware & IoT", "cpu", ("hackrf", "arduino", "uart", "jtag", "openocd", "flashrom", "buspirate")),
    ],
}

CAT_NAME_BY_SLUG = {slug: title for slug, title, _ico in CATEGORIES}
CAT_ICON_BY_SLUG = {slug: ico for slug, _t, ico in CATEGORIES}
PREFIX_TO_SLUG = {f"{i:02d}": slug for i, (slug, _t, _ico) in enumerate(CATEGORIES, start=1)}

ALL_SUB_SLUGS = {}
SUB_PARENT_BY_SLUG = {}
for _parent, _subs in SUBCATEGORIES.items():
    for _sub_slug, _sub_title, _sub_ico, _sub_kws in _subs:
        ALL_SUB_SLUGS[_sub_slug] = (_sub_title, _sub_ico, _sub_kws)
        SUB_PARENT_BY_SLUG[_sub_slug] = _parent

METAPACKAGE_MAP = [
    ("kali-tools-information-gathering", "01-info-gathering"),
    ("kali-tools-vulnerability", "02-vulnerability-analysis"),
    ("kali-tools-web", "03-webapp-analysis"),
    ("kali-tools-database", "04-database-assessment"),
    ("kali-tools-passwords", "05-password-attacks"),
    ("kali-tools-wireless", "06-wireless-attacks"),
    ("kali-tools-bluetooth", "06-wireless-attacks"),
    ("kali-tools-rfid", "06-wireless-attacks"),
    ("kali-tools-sdr", "06-wireless-attacks"),
    ("kali-tools-802-11", "06-wireless-attacks"),
    ("kali-tools-reverse-engineering", "07-reverse-engineering"),
    ("kali-tools-exploitation", "08-exploitation-tools"),
    ("kali-tools-fuzzing", "08-exploitation-tools"),
    ("kali-tools-sniffing-spoofing", "09-sniffing-spoofing"),
    ("kali-tools-voip", "09-sniffing-spoofing"),
    ("kali-tools-post-exploitation", "10-post-exploitation"),
    ("kali-tools-windows-resources", "10-post-exploitation"),
    ("kali-tools-forensics", "11-forensics"),
    ("kali-tools-reporting", "12-reporting-tools"),
    ("kali-tools-social-engineering", "13-social-engineering-tools"),
    ("kali-tools-crypto-stego", "15-extra-tools"),
    ("kali-tools-hardware", "15-extra-tools"),
    ("kali-tools-top10", "15-extra-tools"),
]

SKIP_PKG_PREFIXES = (
    "lib", "fonts-", "font-", "perl", "ruby", "python3-", "python-", "qt", "llvm",
    "clang", "mesa", "x11-", "xfonts-", "gir1.2-", "docutils-", "manpages", "gawk",
    "ucf", "mariadb-", "apache2", "php", "tex-", "texlive-", "default-", "openjdk-",
    "gcc", "g++", "binutils", "cmake", "make", "systemd", "dbus", "udev", "apt",
    "dpkg", "kali-tools-", "kali-linux-", "kali-menu", "kali-defaults", "kali-themes",
)

SKIP_BINS = {
    "sh", "bash", "dash", "zsh", "fish", "env", "test", "true", "false", "echo",
    "cat", "ls", "cp", "mv", "rm", "mkdir", "chmod", "chown", "grep", "egrep",
    "fgrep", "sed", "awk", "gawk", "python", "python3", "perl", "ruby", "irb",
    "php", "java", "javaw", "xdg-open", "sensible-browser", "x-terminal-emulator",
    "qterminal", "kali-exec", "update-alternatives", "sudo", "su",
}


def _inside_kali():
    if os.path.isfile("/etc/os-release"):
        try:
            with open("/etc/os-release", "r", encoding="utf-8", errors="replace") as fh:
                return "ID=kali" in fh.read()
        except OSError:
            pass
    return False


def _sanitize_id(raw):
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "-", str(raw)).strip("-")
    return cleaned.lower() or "tool"


def _strip_field_codes(parts):
    return [p for p in parts if not re.match(r"^%[a-zA-Z]$", p)]


def _extract_kali_cmd(raw_exec, is_terminal):
    """Strip kali-exec / terminal wrappers and return (is_cli, argv_list)."""
    try:
        tokens = _strip_field_codes(shlex.split(raw_exec))
    except ValueError:
        tokens = raw_exec.split()
    if not tokens:
        return is_terminal, []

    while tokens and tokens[0] in (
        "env", "/usr/bin/env", "kali-exec", "/usr/bin/kali-exec",
        "exec-in-shell", "/usr/share/kali-menu/exec-in-shell",
    ):
        if os.path.basename(tokens[0]) == "exec-in-shell":
            is_terminal = True
        tokens.pop(0)

    for tok in tokens[:3]:
        base = os.path.basename(tok)
        if base in ("qterminal", "x-terminal-emulator", "xfce4-terminal", "konsole", "gnome-terminal", "xterm"):
            is_terminal = True
            if "-e" in tokens:
                tokens = tokens[tokens.index("-e") + 1 :]
                break
            if "--" in tokens:
                tokens = tokens[tokens.index("--") + 1 :]
                break

    while tokens and os.path.basename(tokens[0]) == "exec-in-shell":
        is_terminal = True
        tokens.pop(0)

    if len(tokens) >= 3 and os.path.basename(tokens[0]) in ("sh", "bash", "zsh") and tokens[1] in ("-c", "-lc"):
        is_terminal = True
        inner = re.sub(r";\s*(exec\s+)?(bash|sh|\$SHELL|zsh|read\b.*)\s*$", "", tokens[2]).strip()
        segs = [s.strip() for s in inner.split(";") if s.strip()]
        chosen = next((s for s in segs if not s.startswith(("echo ", "printf ", "sleep "))), segs[0] if segs else "")
        try:
            tokens = _strip_field_codes(shlex.split(chosen))
        except ValueError:
            tokens = chosen.split()

    while tokens and os.path.basename(tokens[0]) in ("exec-in-shell", "kali-exec"):
        is_terminal = True
        tokens.pop(0)

    return is_terminal, tokens


def _cache_kali_icon(icon_name):
    """Find Kali icon file locally or in /usr/share/{icons,pixmaps} and cache on host."""
    if not icon_name:
        return KALI_LOGO
    if os.path.isabs(icon_name) and os.path.isfile(icon_name):
        if ICON_CACHE_DIR in icon_name or ASSETS_DIR in icon_name:
            return icon_name
        os.makedirs(ICON_CACHE_DIR, exist_ok=True)
        dst = os.path.join(ICON_CACHE_DIR, os.path.basename(icon_name))
        if not os.path.exists(dst):
            try:
                shutil.copy2(icon_name, dst)
            except OSError:
                return KALI_LOGO
        return dst

    search_globs = [
        f"/usr/share/icons/hicolor/scalable/apps/{icon_name}.svg",
        f"/usr/share/icons/hicolor/scalable/apps/{icon_name}.*",
        f"/usr/share/icons/hicolor/*/apps/{icon_name}.*",
        f"/usr/share/icons/*/scalable/apps/{icon_name}.*",
        f"/usr/share/icons/*/*/apps/{icon_name}.*",
        f"/usr/share/pixmaps/{icon_name}.*",
        f"/usr/share/pixmaps/{icon_name}",
    ]
    matches = [p for pat in search_globs for p in sorted(glob.glob(pat)) if os.path.isfile(p)]
    if matches:
        src = next((m for m in matches if m.endswith(".svg")), matches[-1])
        os.makedirs(ICON_CACHE_DIR, exist_ok=True)
        dst = os.path.join(ICON_CACHE_DIR, os.path.basename(src))
        if not os.path.exists(dst):
            try:
                shutil.copy2(src, dst)
            except OSError:
                return KALI_LOGO
        return dst
    return KALI_LOGO


def _parse_desktop_file(path, require_exec=True):
    """Parse main [Desktop Entry] section cleanly."""
    data = {}
    in_entry = False
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                if s.startswith("["):
                    in_entry = s == "[Desktop Entry]"
                    continue
                if in_entry and "=" in s:
                    k, v = s.split("=", 1)
                    k = k.strip()
                    if k not in data:
                        data[k] = v.strip()
    except OSError:
        return None
    if not data.get("Name"):
        return None
    if require_exec and not data.get("Exec"):
        return None
    return data


def _build_builtin_menu_tree():
    """Build multi-level Kali Linux menu tree from built-in 01..15 categories + subcategories."""
    nodes = []
    cat_to_slug = {}
    for slug, title, fallback_ico in CATEGORIES:
        cat_to_slug[slug.lower()] = slug
        children = []
        for sub_slug, sub_title, sub_ico, _kws in SUBCATEGORIES.get(slug, []):
            cat_to_slug[sub_slug.lower()] = sub_slug
            children.append({
                "slug": sub_slug,
                "title": sub_title,
                "icon": KALI_LOGO,
                "fallback_icon": sub_ico,
                "categories": [sub_slug],
                "filenames": [],
                "children": [],
            })
        nodes.append({
            "slug": slug,
            "title": title,
            "icon": KALI_LOGO,
            "fallback_icon": fallback_ico,
            "categories": [slug],
            "filenames": [],
            "children": children,
        })
    return nodes, cat_to_slug, {}


def _resolve_directory_meta(dir_rel, dir_root):
    """Resolve Name and Icon from a Kali .directory file."""
    if not dir_rel:
        return None, KALI_LOGO
    candidates = [
        os.path.join(dir_root, dir_rel),
        os.path.join(dir_root, "kali", dir_rel),
        os.path.join(DIRS_DIR, dir_rel),
    ]
    for path in candidates:
        if os.path.isfile(path):
            meta = _parse_desktop_file(path, require_exec=False)
            if meta:
                return meta.get("Name"), _cache_kali_icon(meta.get("Icon", ""))
    return None, KALI_LOGO


def _load_kali_official_menu_tree(xml_path=KALI_OFFICIAL_MENU_XML, dir_root=KALI_OFFICIAL_DIRS):
    """Use classic function-based Kali 01..15 menu tree + subcategories (including improved 07-RE)."""
    return _build_builtin_menu_tree()
    try:
        root = ET.parse(xml_path).getroot()
    except (ET.ParseError, OSError):
        return _build_builtin_menu_tree()

    used_slugs = set()
    cat_to_slug = {}
    file_to_slug = {}

    def _unique_slug(raw_name, title):
        base = _sanitize_id(raw_name or title or "submenu")
        slug = base
        idx = 2
        while slug in used_slugs:
            slug = f"{base}-{idx}"
            idx += 1
        used_slugs.add(slug)
        return slug

    def _parse_menu_elem(elem, depth=0):
        raw_name = (elem.findtext("Name") or "").strip()
        dir_rel = (elem.findtext("Directory") or "").strip()
        dir_title, icon = _resolve_directory_meta(dir_rel, dir_root)
        title = dir_title or raw_name or "Kali Submenu"
        child_elems = elem.findall("Menu")

        # Unwrap top-level XDG wrapper nodes (<Name>Applications</Name> or Kali root wrapper)
        if depth == 0 and raw_name.lower() in ("applications", "kali", "kali linux", "debian"):
            unwrapped = []
            for ch in child_elems:
                unwrapped.extend(_parse_menu_elem(ch, depth + 1))
            return unwrapped
        if depth == 1 and raw_name.lower() in ("kali", "kali linux") and child_elems:
            unwrapped = []
            for ch in child_elems:
                unwrapped.extend(_parse_menu_elem(ch, depth + 1))
            return unwrapped

        slug = _unique_slug(raw_name, title)
        cats = []
        fnames = []
        for inc in elem.findall("Include"):
            for ce in inc.findall("Category"):
                c = (ce.text or "").strip()
                if c:
                    cats.append(c)
                    # Deeper matches override shallower ones if duplicated
                    cat_to_slug[c.lower()] = slug
            for fe in inc.findall("Filename"):
                fn = os.path.basename((fe.text or "").strip())
                if fn:
                    fnames.append(fn)
                    file_to_slug[fn] = slug
            for and_el in inc.findall("And"):
                for ce in and_el.findall("Category"):
                    c = (ce.text or "").strip()
                    if c:
                        cats.append(c)
                        cat_to_slug[c.lower()] = slug

        children = []
        for ch in child_elems:
            children.extend(_parse_menu_elem(ch, depth + 1))

        # Preserve fallback parent category slug if official XML uses non-slug IDs
        if raw_name:
            cat_to_slug.setdefault(raw_name.lower(), slug)

        return [{
            "slug": slug,
            "title": title,
            "icon": icon,
            "categories": cats,
            "filenames": fnames,
            "children": children,
        }]

    nodes = _parse_menu_elem(root, 0)
    if not nodes:
        return _build_builtin_menu_tree()

    # Keep Kali 2026.4 official top-level categories cleanly without duplicating legacy 01..15 buckets,
    # while adding our dedicated Reverse Engineering subtree (07-reverse-engineering + 07-01..07-05).
    builtin_nodes, builtin_cats, _ = _build_builtin_menu_tree()
    re_node = next((b for b in builtin_nodes if b["slug"] == "07-reverse-engineering"), None)
    if re_node is not None and not any(n["slug"] == "07-reverse-engineering" for n in nodes):
        re_node["title"] = "Reverse Engineering"
        nodes.append(re_node)
    for k, v in builtin_cats.items():
        if v == "07-reverse-engineering" or v.startswith("07-"):
            cat_to_slug.setdefault(k, v)

    nodes.sort(key=lambda n: (1 if n["slug"] == "07-reverse-engineering" else 0, n["title"].lower()))
    return nodes, cat_to_slug, file_to_slug


def _map_kali_category(cats_raw):
    """Map XDG/Kali Desktop Categories string to an official Kali 01..15 parent slug."""
    tokens = [c.strip().lower() for c in cats_raw.split(";") if c.strip()]
    for tok in tokens:
        clean = tok[len("x-kalidb-"):] if tok.startswith("x-kalidb-") else tok
        m = re.match(r"^(\d{2})(?:-\d{2})?-", clean)
        if m and m.group(1) in PREFIX_TO_SLUG:
            return PREFIX_TO_SLUG[m.group(1)]

    joined = " ".join(tokens)
    kw_map = (
        ("01-info-gathering", ("info-gathering", "recon", "reconnaissance", "dns", "osint", "scanner", "enumeration", "host-information", "identity-information", "network-information")),
        ("02-vulnerability-analysis", ("vulnerability", "vuln", "cis", "compliance")),
        ("03-webapp-analysis", ("web", "webapp", "http", "proxy", "cms")),
        ("04-database-assessment", ("database", "sql")),
        ("05-password-attacks", ("password", "cracker", "bruteforce", "wordlist", "credential", "brute-force", "hash-identification")),
        ("06-wireless-attacks", ("wireless", "wifi", "bluetooth", "rfid", "sdr", "radio-frequency")),
        ("07-reverse-engineering", ("reverse", "disassembl", "debug", "binary", "decompiler")),
        ("08-exploitation-tools", ("exploit", "fuzz", "initial-access", "execution", "persistence", "privilege-escalation", "resource-development", "defense-evasion")),
        ("09-sniffing-spoofing", ("sniff", "spoof", "network", "packet", "voip", "mitm", "discovery", "collection")),
        ("10-post-exploitation", ("post-exploit", "tunnel", "backdoor", "c2", "pivoting", "command-and-control", "lateral-movement", "exfiltration", "impact")),
        ("11-forensics", ("forensic", "carving", "memory", "autopsy")),
        ("12-reporting-tools", ("report", "documentation", "note")),
        ("13-social-engineering-tools", ("social", "phish")),
        ("14-system-services", ("service", "daemon", "postgresql", "openvas")),
    )
    for slug, kws in kw_map:
        if any(kw in joined for kw in kws):
            return slug
    return None


def _kw_match(kw, name_low, hay):
    """Match a tool or protocol keyword accurately without false substring hits."""
    if kw.endswith(("-", "_")):
        return kw in hay
    if kw in name_low:
        return True
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", hay))


def _score_subcategories(candidates, hay, name_low=""):
    """Return highest-scoring (sub_slug, score) across candidate subcategory tuples."""
    best_slug = None
    best_score = 0
    for sub_slug, _title, _ico, kws in candidates:
        score = sum(len(kw) + 2 for kw in kws if _kw_match(kw, name_low, hay))
        if score > best_score:
            best_score = score
            best_slug = sub_slug
    return best_slug, best_score


def _classify_subcategory(
    parent_slug,
    name,
    comment,
    cats_raw="",
    official_cat_to_slug=None,
    filename=None,
    official_file_to_slug=None,
):
    """Map a Kali tool cleanly into an official/built-in nested subcategory or direct parent slug."""
    name_low = (name or "").lower()
    hay = f"{name} {comment} {cats_raw}".lower()
    re_slug, re_score = _score_subcategories(SUBCATEGORIES["07-reverse-engineering"], hay, name_low=name_low)
    if re_slug and re_score >= 5:
        return re_slug

    if official_file_to_slug and filename and filename in official_file_to_slug:
        return official_file_to_slug[filename]

    tokens = [c.strip() for c in (cats_raw or "").split(";") if c.strip()]
    if official_cat_to_slug and tokens:
        matched = []
        for tok in tokens:
            t_low = tok.lower()
            clean = t_low[len("x-kalidb-"):] if t_low.startswith("x-kalidb-") else t_low
            slug = official_cat_to_slug.get(t_low) or official_cat_to_slug.get(clean)
            if slug:
                specificity = (1 if re.match(r"^\d{2}-\d{2}-", slug) else 0, len(slug))
                matched.append((specificity, slug))
        if matched:
            matched.sort(reverse=True)
            return matched[0][1]

    for tok in tokens:
        t_low = tok.lower()
        clean = t_low[len("x-kalidb-"):] if t_low.startswith("x-kalidb-") else t_low
        if clean in ALL_SUB_SLUGS:
            return clean

    name_low = (name or "").lower()
    hay = f"{name} {comment} {cats_raw}".lower()
    if parent_slug and parent_slug in SUBCATEGORIES and parent_slug != "15-extra-tools":
        subs = SUBCATEGORIES[parent_slug]
        if not subs:
            return official_cat_to_slug.get(parent_slug, parent_slug) if official_cat_to_slug else parent_slug
        best_slug, best_score = _score_subcategories(subs, hay, name_low=name_low)
        if best_slug and best_score > 0:
            if parent_slug == "07-reverse-engineering" or not official_cat_to_slug or "reconnaissance" not in official_cat_to_slug:
                return best_slug
        if official_cat_to_slug and "reconnaissance" in official_cat_to_slug:
            mitre_fallback = {
                "01-info-gathering": "reconnaissance",
                "02-vulnerability-analysis": "vulnerability-scanning",
                "03-webapp-analysis": "web-scanning",
                "04-database-assessment": "discovery",
                "05-password-attacks": "credential-access",
                "06-wireless-attacks": "wifi",
                "08-exploitation-tools": "initial-access",
                "09-sniffing-spoofing": "discovery",
                "10-post-exploitation": "command-and-control",
                "11-forensics": "forensics",
                "12-reporting-tools": "services",
                "13-social-engineering-tools": "initial-access",
                "14-system-services": "services",
                "15-extra-tools": "services",
            }
            mapped = mitre_fallback.get(parent_slug)
            if mapped and mapped in official_cat_to_slug:
                return official_cat_to_slug[mapped]
        return parent_slug

    # Rescue clear 01..14 tools out of the 15-extra-tools fallback bucket
    if parent_slug == "15-extra-tools":
        cross_best = (0, None)
        for p_slug, _t, _i in CATEGORIES[:-1]:
            c_slug, c_score = _score_subcategories(SUBCATEGORIES.get(p_slug, []), hay, name_low=name_low)
            if c_slug and c_score > cross_best[0]:
                cross_best = (c_score, c_slug)
        if cross_best[1] and cross_best[0] >= 5:
            return cross_best[1]

    best_slug, best_score = _score_subcategories(SUBCATEGORIES.get(parent_slug or "15-extra-tools", []), hay, name_low=name_low)
    if best_slug and best_score > 0:
        return best_slug
    return parent_slug or "15-extra-tools"


def _write_desktop(filename, name, comment, exec_cmd, icon, cat_slugs):
    if isinstance(cat_slugs, str):
        cat_slugs = [cat_slugs]
    xdg_cats = ";".join(f"X-KaliDB-{s}" for s in cat_slugs if s)
    path = os.path.join(APPS_DIR, filename)
    lines = [
        "[Desktop Entry]",
        "Type=Application",
        f"Name={name}",
        f"Comment={comment or 'Kali Linux security tool'}",
        f"Exec={exec_cmd}",
        f"Icon={icon}",
        "Terminal=false",
        f"Categories={xdg_cats};",
        "StartupNotify=true",
    ]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def _cleanup_old_entries():
    os.makedirs(APPS_DIR, exist_ok=True)
    os.makedirs(DIRS_DIR, exist_ok=True)
    os.makedirs(MENU_DIR, exist_ok=True)
    for p in glob.glob(os.path.join(APPS_DIR, "kali-db-*.desktop")):
        try:
            os.remove(p)
        except OSError:
            pass
    _cleanup_old_directories()


def _cleanup_old_directories():
    os.makedirs(DIRS_DIR, exist_ok=True)
    os.makedirs(MENU_DIR, exist_ok=True)
    for p in glob.glob(os.path.join(DIRS_DIR, "kali-db*.directory")):
        try:
            os.remove(p)
        except OSError:
            pass


def _write_menu_and_directories(menu_tree, populated_slugs):
    """Emit arbitrary-depth nested `<Menu>` XML + `.directory` files, pruning empty branches."""
    with open(os.path.join(DIRS_DIR, "kali-db.directory"), "w", encoding="utf-8") as fh:
        fh.write(
            "[Desktop Entry]\n"
            "Type=Directory\n"
            "Name=Kali Linux\n"
            f"Icon={KALI_LOGO}\n"
        )

    populated = set(populated_slugs)

    def _emit_node(node, indent="    "):
        slug = node["slug"]
        child_blocks = []
        for child in node.get("children", []):
            child_blocks.extend(_emit_node(child, indent + "  "))

        has_direct = slug in populated
        if not has_direct and not child_blocks:
            return []

        dir_fn = f"kali-db-{_sanitize_id(slug)}.directory"
        dir_icon = node.get("icon") or KALI_LOGO
        with open(os.path.join(DIRS_DIR, dir_fn), "w", encoding="utf-8") as dfh:
            dfh.write(
                "[Desktop Entry]\n"
                "Type=Directory\n"
                f"Name={node['title']}\n"
                f"Icon={dir_icon}\n"
            )

        out = [
            f"{indent}<Menu>",
            f"{indent}  <Name>{escape(node['slug'])}</Name>",
            f"{indent}  <Directory>{escape(dir_fn)}</Directory>",
        ]
        if has_direct:
            out.extend([
                f"{indent}  <Include>",
                f"{indent}    <Category>X-KaliDB-{escape(slug)}</Category>",
                f"{indent}  </Include>",
            ])
        out.extend(child_blocks)
        out.append(f"{indent}</Menu>")
        return out

    lines = [
        '<!DOCTYPE Menu PUBLIC "-//freedesktop//DTD Menu 1.0//EN"',
        ' "http://www.freedesktop.org/standards/menu-spec/menu-1.0.dtd">',
        "<Menu>",
        "  <Name>Applications</Name>",
        "  <Menu>",
        "    <Name>Kali Linux</Name>",
        "    <Directory>kali-db.directory</Directory>",
        "    <Include>",
        "      <Category>X-KaliDB-Root</Category>",
        "    </Include>",
    ]
    for node in menu_tree:
        lines.extend(_emit_node(node, "    "))
    lines.extend(["  </Menu>", "</Menu>"])

    with open(MENU_FILE, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def _write_root_helper_entries(include_sync=True):
    with open(os.path.join(APPS_DIR, "kali-db-terminal.desktop"), "w", encoding="utf-8") as fh:
        fh.write(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Kali Linux Terminal\n"
            "Comment=Open interactive rootful Kali Linux Distrobox shell\n"
            f"Exec={KALI_RUN} --shell\n"
            f"Icon={KALI_LOGO}\n"
            "Terminal=false\n"
            "Categories=X-KaliDB-Root;\n"
            "StartupNotify=true\n"
        )
    if include_sync:
        with open(os.path.join(APPS_DIR, "kali-db-sync.desktop"), "w", encoding="utf-8") as fh:
            fh.write(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Sync Kali Tools Menu\n"
                "Comment=Refresh Kali Linux menu entries from installed packages\n"
                "Exec=kitty --title \"Kali Menu Sync\" bash -lc 'kali-menu-sync; read -rp \"Press Enter...\"'\n"
                f"Icon={KALI_LOGO}\n"
                "Terminal=false\n"
                "Categories=X-KaliDB-Root;\n"
                "StartupNotify=true\n"
            )


def seed_placeholder():
    """Bootstrap clean Kali Linux root menu structure before running inside Kali."""
    _cleanup_old_entries()
    _write_root_helper_entries(include_sync=True)
    menu_tree, _, _ = _build_builtin_menu_tree()
    _write_menu_and_directories(menu_tree, [])
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", APPS_DIR], stderr=subprocess.DEVNULL)
    print("Seeded placeholder Kali Linux menu (run `kali-menu-sync` to populate tools).")
    return 0


def nest_existing_host_entries():
    """Reorganize existing host kali-db-*.desktop entries into nested multi-level submenus immediately."""
    os.makedirs(APPS_DIR, exist_ok=True)
    _cleanup_old_directories()
    menu_tree, official_cat_to_slug, official_file_to_slug = _build_builtin_menu_tree()

    populated = set()
    updated = 0
    for dp in sorted(glob.glob(os.path.join(APPS_DIR, "kali-db-*.desktop"))):
        base = os.path.basename(dp)
        if base in ("kali-db-terminal.desktop", "kali-db-sync.desktop"):
            continue
        meta = _parse_desktop_file(dp)
        if not meta:
            continue
        cats_raw = meta.get("Categories", "")
        parent_slug = _map_kali_category(cats_raw) or "15-extra-tools"
        sub_slug = _classify_subcategory(
            parent_slug,
            meta.get("Name", ""),
            meta.get("Comment", ""),
            "",
        )
        populated.add(sub_slug)

        try:
            with open(dp, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
            new_lines = []
            replaced = False
            for line in lines:
                if line.startswith("Categories="):
                    new_lines.append(f"Categories=X-KaliDB-{sub_slug};\n")
                    replaced = True
                else:
                    new_lines.append(line)
            if not replaced:
                new_lines.append(f"Categories=X-KaliDB-{sub_slug};\n")
            with open(dp, "w", encoding="utf-8") as fh:
                fh.writelines(new_lines)
            updated += 1
        except OSError:
            continue

    _write_menu_and_directories(menu_tree, populated)
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", APPS_DIR], stderr=subprocess.DEVNULL)
    print(f"Nested {updated} existing Kali host entries into {len(populated)} subcategories.")
    return 0


def _collect_tree_slugs(nodes):
    out = set()
    for n in nodes:
        out.add(n["slug"])
        out.update(_collect_tree_slugs(n.get("children", [])))
    return out


def _resolve_menu_slug(slug, valid_slugs, official_cat_to_slug=None):
    if slug in valid_slugs:
        return slug
    pref_map = {
        "01": "reconnaissance",
        "02": "vulnerability-scanning",
        "03": "web-scanning",
        "04": "discovery",
        "05": "credential-access",
        "06": "wifi",
        "07": "07-reverse-engineering",
        "08": "initial-access",
        "09": "discovery",
        "10": "command-and-control",
        "11": "forensics",
        "12": "services",
        "13": "initial-access",
        "14": "services",
        "15": "services",
    }
    m = re.match(r"^(\d{2})-", str(slug or ""))
    if m and m.group(1) in pref_map:
        cand = pref_map[m.group(1)]
        if cand in valid_slugs:
            return cand
        if official_cat_to_slug and cand in official_cat_to_slug and official_cat_to_slug[cand] in valid_slugs:
            return official_cat_to_slug[cand]
    if "15-extra-tools" in valid_slugs:
        return "15-extra-tools"
    if "services" in valid_slugs:
        return "services"
    return next(iter(valid_slugs)) if valid_slugs else slug


def sync_inside_kali():
    """Full Pass 1 (official kali-applications.menu .desktop) + Pass 2 (CLI tools) sync inside Kali."""
    _cleanup_old_entries()
    _write_root_helper_entries(include_sync=True)

    menu_tree, official_cat_to_slug, official_file_to_slug = _load_kali_official_menu_tree()
    valid_slugs = _collect_tree_slugs(menu_tree)

    populated = set()
    covered_bins = set()
    gui_count = 0
    cli_pass1_count = 0
    cli_pass2_count = 0

    # Pass 1: Existing Kali / security .desktop files inside container
    desktop_paths = sorted(glob.glob("/usr/share/applications/*.desktop"))
    extra_security_keywords = (
        "kali", "burp", "wireshark", "ghidra", "zaproxy", "maltego", "armitage",
        "cutter", "kismet", "ettercap", "fern", "ophcrack", "zenmap", "cherrytree",
        "dbeaver", "sqlitebrowser",
    )

    for dp in desktop_paths:
        base = os.path.basename(dp)
        if base.startswith("distrobox"):
            continue
        entry = _parse_desktop_file(dp)
        if not entry:
            continue
        in_official_menu = base in official_file_to_slug
        if entry.get("NoDisplay", "").lower() == "true" and not (base.startswith("kali-") or in_official_menu):
            continue

        cats_raw = entry.get("Categories", "")
        parent_slug = _map_kali_category(cats_raw)
        if not in_official_menu and parent_slug is None:
            # Check if Categories matches Kali official XML directly
            has_official_cat = any(
                c.strip().lower() in official_cat_to_slug
                for c in cats_raw.split(";")
                if c.strip()
            )
            if has_official_cat:
                parent_slug = "15-extra-tools"
            else:
                hay = f"{base} {entry.get('Name', '')} {entry.get('Comment', '')}".lower()
                if base.startswith("kali-") or any(kw in hay for kw in extra_security_keywords):
                    parent_slug = "15-extra-tools"
                else:
                    continue

        is_term = entry.get("Terminal", "").lower() == "true"
        is_cli, argv = _extract_kali_cmd(entry["Exec"], is_term)
        if not argv:
            continue

        bin_name = os.path.basename(argv[0])
        if bin_name in SKIP_BINS:
            continue
        covered_bins.add(bin_name)

        target_slug = _classify_subcategory(
            parent_slug,
            entry["Name"],
            entry.get("Comment", ""),
            cats_raw,
            official_cat_to_slug=official_cat_to_slug,
            filename=base,
            official_file_to_slug=official_file_to_slug,
        )

        quoted_cmd = " ".join(shlex.quote(tok) for tok in argv)
        title = entry["Name"]
        if is_cli:
            exec_cmd = f"{KALI_RUN} --cli {shlex.quote(title)} {quoted_cmd}"
            cli_pass1_count += 1
        else:
            exec_cmd = f"{KALI_RUN} --gui {quoted_cmd}"
            gui_count += 1

        icon_path = _cache_kali_icon(entry.get("Icon", ""))
        out_fn = f"kali-db-app-{_sanitize_id(os.path.splitext(base)[0])}.desktop"
        target_slug = _resolve_menu_slug(target_slug, valid_slugs, official_cat_to_slug)
        _write_desktop(out_fn, title, entry.get("Comment", ""), exec_cmd, icon_path, target_slug)
        populated.add(target_slug)

    # Pass 2: Installed CLI-only tools from kali-tools-* metapackages without .desktop entries
    installed_pkgs = {}
    try:
        dq = subprocess.check_output(
            ["dpkg-query", "-W", "-f=${Package}\t${Status}\t${binary:Summary}\n"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        for line in dq.splitlines():
            parts = line.split("\t", 2)
            if len(parts) >= 2 and "install ok installed" in parts[1]:
                installed_pkgs[parts[0]] = parts[2].strip() if len(parts) > 2 else ""
    except Exception:
        installed_pkgs = {}

    pkg_to_slug = {}
    for meta_pkg, slug in METAPACKAGE_MAP:
        try:
            deps_out = subprocess.check_output(
                ["apt-cache", "depends", "--no-pre-depends", "--no-breaks", "--no-replaces", "--no-enhances", meta_pkg],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            for dline in deps_out.splitlines():
                m = re.match(r"^\s*(?:Depends|Recommends):\s*<?([a-z0-9][a-z0-9+.-]+)>?", dline)
                if not m:
                    continue
                pkg = m.group(1)
                if pkg not in installed_pkgs:
                    continue
                if any(pkg.startswith(pref) for pref in SKIP_PKG_PREFIXES):
                    continue
                if pkg not in pkg_to_slug or slug != "15-extra-tools":
                    pkg_to_slug[pkg] = slug
        except Exception:
            pass

    for re_pkg in (
        "imhex", "rizin", "rizin-cutter", "gdb-multiarch", "ltrace", "strace",
        "checksec", "upx-ucl", "patchelf", "hexedit", "python3-pwntools",
        "python3-ropgadget", "ropper", "yara", "nasm", "edb-debugger",
    ):
        if re_pkg in installed_pkgs:
            pkg_to_slug[re_pkg] = "07-reverse-engineering"

    for pkg, parent_slug in sorted(pkg_to_slug.items()):
        try:
            files_out = subprocess.check_output(["dpkg", "-L", pkg], text=True, stderr=subprocess.DEVNULL)
        except Exception:
            continue
        bins = []
        for fpath in files_out.splitlines():
            if re.match(r"^/(?:usr/)?s?bin/([^/]+)$", fpath) and os.path.isfile(fpath) and os.access(fpath, os.X_OK):
                b = os.path.basename(fpath)
                if b not in SKIP_BINS and not b.endswith("-config"):
                    bins.append(b)
        if not bins:
            continue

        bins.sort(key=lambda b: (0 if b == pkg else (1 if pkg.startswith(b) or b.startswith(pkg) else 2), len(b), b))
        chosen_bins = [b for b in bins if b not in covered_bins][:3]
        summary = installed_pkgs.get(pkg, f"Kali CLI tool ({pkg})")

        for b in chosen_bins:
            covered_bins.add(b)
            sub_slug = _classify_subcategory(
                parent_slug,
                b,
                summary,
                "",
                official_cat_to_slug=official_cat_to_slug,
            )
            sub_slug = _resolve_menu_slug(sub_slug, valid_slugs, official_cat_to_slug)
            exec_cmd = f"{KALI_RUN} --cli {shlex.quote(b)} {shlex.quote(b)}"
            out_fn = f"kali-db-cli-{_sanitize_id(b)}.desktop"
            _write_desktop(out_fn, b, summary, exec_cmd, KALI_LOGO, sub_slug)
            populated.add(sub_slug)
            cli_pass2_count += 1

    for b, desc, sub_slug in (
        ("frida", "Frida dynamic instrumentation CLI REPL", "07-02-debuggers-instrumentation"),
        ("frida-ps", "List processes & apps with Frida", "07-02-debuggers-instrumentation"),
        ("frida-trace", "Dynamically trace function calls with Frida", "07-02-debuggers-instrumentation"),
    ):
        if b not in covered_bins and shutil.which(b):
            covered_bins.add(b)
            exec_cmd = f"{KALI_RUN} --cli {shlex.quote(b)} {shlex.quote(b)}"
            out_fn = f"kali-db-cli-{_sanitize_id(b)}.desktop"
            _write_desktop(out_fn, b, desc, exec_cmd, KALI_LOGO, sub_slug)
            populated.add(sub_slug)
            cli_pass2_count += 1

    _write_menu_and_directories(menu_tree, populated)
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", APPS_DIR], stderr=subprocess.DEVNULL)

    print(
        f"Kali Linux menu synced: {len(populated)} subcategories, "
        f"{gui_count} GUI apps, {cli_pass1_count} Kali .desktop CLI tools, "
        f"{cli_pass2_count} auto-generated CLI tools."
    )
    return 0


def main():
    parser = argparse.ArgumentParser(description="Sync Kali Linux Distrobox tools into XDG Applications menu.")
    parser.add_argument("--seed-placeholder", action="store_true", help="Create base Kali Linux menu entry from host.")
    parser.add_argument("--nest-existing", action="store_true", help="Reorganize existing host kali-db entries into nested submenus.")
    args = parser.parse_args()

    if args.seed_placeholder:
        return seed_placeholder()
    if args.nest_existing:
        return nest_existing_host_entries()

    if not _inside_kali():
        if shutil.which("distrobox"):
            res = subprocess.run(
                ["distrobox", "enter", "--root", "kali", "--", os.path.abspath(__file__)],
            )
            return res.returncode
        print("Error: run this inside Kali Distrobox (`distrobox enter --root kali`).", file=sys.stderr)
        return 1

    return sync_inside_kali()


if __name__ == "__main__":
    sys.exit(main())
