# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
"""Guest side of `fixture.sandbox_reach`. Runs in a sandbox with only `python3`.

The mode is the first argument and the configuration is JSON in `SPS_REACH`; each mode prints one
JSON line.

- `addresses`: the addresses the sandbox can discover about itself (route sources, its host name,
  /proc and the `ip`, `ifconfig` and `hostname` tools when present), its gateways and interfaces.
- `listen`: bind one listener per address in `listeners`, write their status to a file named
  for the nonce in the temporary directory, and answer each connection with `<nonce> <kind>`
  until `serve_seconds` pass.
- `status`: wait up to ten seconds for that file and print it.
- `connect`: try each `[host, port]` target and say whether a listener answered with the nonce.

Every reader of the system is best effort, so the script runs on any POSIX system with Python 3.
"""

import concurrent.futures
import ipaddress
import json
import os
import re
import select
import shutil
import socket
import subprocess
import sys
import tempfile
import time

CONFIG = json.loads(os.environ.get("SPS_REACH", "{}"))
STATUS_FILE = os.path.join(tempfile.gettempdir(), f"{CONFIG.get('nonce', 'sps-reach')}.json")


def _add(found, text):
    text = text.strip().strip("[]")
    scope = ""
    if "%" in text:
        text, scope = text.split("%", 1)
    try:
        address = ipaddress.ip_address(text)
    except ValueError:
        return
    if address.is_loopback or address.is_unspecified or address.is_multicast:
        return
    if address.version == 6 and address.is_link_local:
        if scope:
            found.add(f"{address}%{scope}")
        return
    found.add(str(address))


def _tool(argv):
    if shutil.which(argv[0]) is None:
        return ""
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=10, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _lines(path):
    try:
        with open(path, encoding="ascii", errors="replace") as source:
            return source.read().splitlines()
    except OSError:
        return []


def addresses():
    found, gateways = set(), set()
    for family, destination in (
        (socket.AF_INET, "192.0.2.1"),
        (socket.AF_INET, "10.255.255.254"),
        (socket.AF_INET6, "2001:db8::1"),
    ):
        try:
            with socket.socket(family, socket.SOCK_DGRAM) as probe:
                probe.connect((destination, 9))
                _add(found, probe.getsockname()[0])
        except OSError:
            pass
    hostname = socket.gethostname()
    for name in {hostname, socket.getfqdn()}:
        try:
            for info in socket.getaddrinfo(name, None):
                _add(found, info[4][0])
        except OSError:
            pass
    trie = _lines("/proc/net/fib_trie")
    for index, line in enumerate(trie[1:], start=1):
        match = re.search(r"([0-9.]+)\s*$", trie[index - 1])
        if "/32 host LOCAL" in line and match:
            _add(found, match.group(1))
    for line in _lines("/proc/net/if_inet6"):
        parts = line.split()
        if len(parts) >= 6:
            text = ":".join(parts[0][i : i + 4] for i in range(0, 32, 4))
            _add(found, f"{text}%{parts[5]}")
    for line in _tool(["ip", "-o", "addr"]).splitlines():
        match = re.search(r"\sinet6?\s+([0-9a-fA-F.:]+)/\d+", line)
        words = line.split()
        if match and len(words) > 1:
            _add(found, f"{match.group(1)}%{words[1]}")
    for line in _tool(["ifconfig"]).splitlines():
        match = re.search(r"inet6?\s+(?:addr:)?([0-9a-fA-F.:%]+)", line)
        if match:
            _add(found, match.group(1))
    for word in _tool(["hostname", "-I"]).split():
        _add(found, word)
    for line in _lines("/proc/net/route")[1:]:
        parts = line.split()
        try:
            gateway = int(parts[2], 16)
        except (IndexError, ValueError):
            continue
        if gateway:
            gateways.add(socket.inet_ntoa(gateway.to_bytes(4, "little")))
    for line in (_tool(["ip", "route"]) + _tool(["ip", "-6", "route"])).splitlines():
        match = re.search(r"via\s+([0-9a-fA-F.:]+)(?:\s+dev\s+(\S+))?", line)
        if match:
            text = match.group(1)
            if text.lower().startswith("fe80") and match.group(2):
                text = f"{text}%{match.group(2)}"
            gateways.add(text)
    try:
        interfaces = [name for _, name in socket.if_nameindex()]
    except OSError:
        interfaces = []
    return {
        "addresses": sorted(found),
        "gateways": sorted(gateways),
        "hostname": hostname,
        "interfaces": interfaces,
    }


def listen():
    servers, status = {}, []
    for kind, address, port in CONFIG["listeners"]:
        family = socket.AF_INET6 if ":" in address else socket.AF_INET
        try:
            sockaddr = socket.getaddrinfo(
                address, port, family, socket.SOCK_STREAM, 0, socket.AI_NUMERICHOST
            )[0][4]
            server = socket.socket(family, socket.SOCK_STREAM)
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if family == socket.AF_INET6:
                server.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
            server.bind(sockaddr)
            server.listen(64)
            server.setblocking(False)
        except OSError:
            status.append([kind, address, port, False])
            continue
        servers[server] = kind
        status.append([kind, address, port, True])
    path = STATUS_FILE
    with open(path + ".tmp", "w", encoding="ascii") as sink:
        json.dump(status, sink)
    os.replace(path + ".tmp", path)
    deadline = time.monotonic() + CONFIG["serve_seconds"]
    while servers and time.monotonic() < deadline:
        ready, _, _ = select.select(list(servers), [], [], 1.0)
        for server in ready:
            try:
                client, _ = server.accept()
            except OSError:
                continue
            try:
                client.sendall(f"{CONFIG['nonce']} {servers[server]}\n".encode())
            except OSError:
                pass
            client.close()


def status():
    deadline = time.monotonic() + 10
    while True:
        try:
            with open(STATUS_FILE, encoding="ascii") as source:
                return {"listeners": json.load(source)}
        except (OSError, ValueError):
            if time.monotonic() > deadline:
                return {"listeners": None}
        select.select([], [], [], 0.25)


def _try(target):
    host, port = target
    try:
        infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    except OSError:
        return None
    for family, kind, proto, _, sockaddr in infos[:2]:
        with socket.socket(family, kind, proto) as client:
            client.settimeout(3.0)
            try:
                client.connect(sockaddr)
                data = client.recv(200).decode(errors="replace")
            except OSError:
                continue
        if data.startswith(CONFIG["nonce"] + " "):
            return data.split()[1]
    return None


def connect():
    with concurrent.futures.ThreadPoolExecutor(max_workers=32) as pool:
        answers = list(pool.map(_try, CONFIG["targets"]))
    return {"answers": answers}


if __name__ == "__main__":
    MODE = sys.argv[1]
    if MODE == "listen":
        listen()
    else:
        print(json.dumps({"addresses": addresses, "status": status, "connect": connect}[MODE]()))
