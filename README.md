# VirtDeck

A lightweight, modern web UI for managing KVM/libvirt virtual machines on **non-systemd** Linux:

| Distro | Init systems supported |
|---|---|
| **Alpine** | OpenRC |
| **Void** | runit |
| **Artix** | OpenRC, runit, s6, dinit |

Flask + libvirt-python on the backend; a dependency-free single-page app on the frontend; a vendored noVNC for the in-browser console. No Node, no build step, no CDN — it works on air-gapped hosts.

## Features

- **Dashboard** — host CPU and memory, KVM availability, running machines with live CPU%
- **Machines** — start, shut down, reboot, pause/resume, force reset/off, autostart, clone, delete (optionally with disks)
- **New-machine wizard** — ISO picker, vCPU/RAM sliders, disk size and pool, network, BIOS or UEFI, Linux/Windows presets (virtio vs. SATA/e1000e + Hyper-V enlightenments)
- **Console** — noVNC over an authenticated WebSocket proxy; Ctrl+Alt+Del, type-text, scale/1:1, fullscreen. VNC only ever listens on 127.0.0.1.
- **Snapshots** — take, revert, delete
- **Settings** — change vCPU/RAM, swap or eject CD media, and edit the raw domain XML
- **Storage** — pools (create dir pools, start/stop/autostart), volumes (create qcow2/raw, resize, delete), **upload ISOs from the browser** or have the **server download an ISO from a URL** with progress
- **Virtual networks** — libvirt NAT, isolated, routed or host-bridge networks; DHCP leases
- **Host network** — create **bridges**, **bonds** (LACP/802.3ad, active-backup, balance-alb/tlb/xor/rr) and **VLANs**, and set static/DHCP/SLAAC addressing, gateways, DNS and MTU on the host. Changes apply live and **roll back automatically unless you confirm them**. They're re-applied at boot under every init system.
- Dark and light themes, works on mobile

## Install

```sh
tar xzf virtdeck-1.1.0.tar.gz && cd virtdeck
sudo ./install.sh            # doas ./install.sh on Alpine
```

The installer:

1. Detects the distro and the running init (OpenRC / runit / s6 / dinit).
2. Installs libvirt, QEMU, OVMF, dnsmasq and the Python libvirt bindings from the distro repos (Artix: the matching `libvirt-<init>` and `dbus-<init>` service packages).
3. Loads `kvm`, `kvm_intel`/`kvm_amd`, `tun` and `vhost_net`, and makes them persistent.
4. Lets the `libvirt` group use the libvirt socket (`unix_sock_group`, `0770`, `auth_unix_rw = "none"`). The original file is backed up to `libvirtd.conf.virtdeck.bak`.
5. Enables and starts `virtlogd`, `virtlockd` and `libvirtd`, and creates the `default` NAT network plus the `default` (images) and `isos` storage pools if they are missing.
6. Installs VirtDeck to `/opt/virtdeck` (a venv that reuses the system libvirt bindings), creates the unprivileged `virtdeck` user in the `libvirt` group, and sets the admin password.
7. Installs and starts the service for your init system.

Then open `http://<server>:8080` and sign in as `admin`.

Non-interactive install:

```sh
sudo VIRTDECK_PASSWORD='s3cret-pass' ./install.sh --yes --bind 0.0.0.0:8080
```

Other flags: `--no-packages` (you manage packages yourself) and `--no-libvirt-cfg` (don't touch `libvirtd.conf`).

## Managing the service

| Init | Commands | Logs |
|---|---|---|
| OpenRC | `rc-service virtdeck restart` | `/var/log/virtdeck.log` |
| runit (Void) | `sv restart virtdeck` | `/var/log/virtdeck/current` |
| runit (Artix) | `sv restart virtdeck` (SVDIR=/run/runit/service) | `/var/log/virtdeck/current` |
| s6 | `s6-rc -d change virtdeck && s6-rc -u change virtdeck` | s6 catch-all logger |
| dinit | `dinitctl restart virtdeck` | `/var/log/virtdeck.log` |

Change the password with `virtdeck-passwd`, then restart the service.

## Host network (bridges, bonds, VLANs)

Open **Host network** in the sidebar. You'll see every interface on the host as a tree (bond members under their bond, ports under their bridge), plus the part VirtDeck manages.

Typical setups:

| Goal | How |
|---|---|
| Put VMs directly on the LAN | Click **Bridge it** next to your NIC. Leave "Move IP settings to this bridge" ticked so the host keeps its address (DHCP stays DHCP, static stays static). Then pick "Host bridge br0" in the New-machine wizard. |
| LACP across two NICs | **Add → Bond / LACP**, mode *LACP (802.3ad)*, select both NICs, choose the LACP rate and hash policy (e.g. `layer3+4`). Configure the switch ports as an LACP group first. Then create a bridge with `bond0` as its port for VMs. |
| Failover without switch config | Bond with mode *active-backup* (optionally pick a primary NIC). |
| VLAN for VMs | **Add → VLAN** on `bond0`/`eth0` (e.g. ID 30 → `bond0.30`), then a bridge `br30` with `bond0.30` as its port. Point a VM at `br30`. |
| Jumbo frames / storage NIC | **Configure** on a NIC: MTU 9000, static IP, no gateway. |

**How applying works**

1. Edits go into a *draft*; nothing touches the host until you click **Review & apply**.
2. The review dialog lists the exact `ip` commands. You pick a rollback timer (1, 2 or 5 minutes).
3. After applying, a banner asks you to **Keep changes**. Being able to click it proves you can still reach the box. If you can't (wrong gateway, switch not set up for LACP, …), VirtDeck reverts on its own: it removes what it created, re-attaches ports and restores the previous addresses, routes and DHCP clients. Unconfirmed changes are also reverted if the service restarts.
4. Only confirmed configs are saved (`/etc/virtdeck/network.json`) and re-applied at boot, before libvirtd starts. OpenRC uses the `virtdeck-net` service. Void uses a runit stage-1 core-service. Artix uses a runit/s6 oneshot or a dinit scripted service.

**Under the hood:** the web app stays unprivileged. A small root helper (`virtdeck.netd`), started by the service launcher, applies changes. It listens on `/run/virtdeck/netd.sock` (root:virtdeck 0660, peer UID checked), validates everything again, and only runs `ip` with argument lists, never a shell. It refuses to touch `lo` or libvirt/container interfaces (`virbr*`, `vnet*`, `docker*`, …).

**Coexisting with the distro's networking**

- NICs that become bond/bridge members have their DHCP clients stopped. If `/etc/dhcpcd.conf` exists, VirtDeck keeps a marked `denyinterfaces` block in it so dhcpcd leaves them alone.
- On Alpine, remove or comment out a NIC's stanza in `/etc/network/interfaces` once it's part of a VirtDeck bridge or bond. Otherwise `networking` will run DHCP on it at boot before VirtDeck enslaves it.
- Prefer the distro's own tooling? **Export** produces ifupdown-ng config (Alpine `/etc/network/interfaces`) or a plain `ip` shell script.
- Disable the feature entirely with `HOSTNET=0` in the config.

## Configuration — `/etc/virtdeck/virtdeck.conf`

| Key | Default | Notes |
|---|---|---|
| `LIBVIRT_URI` | `qemu:///system` | Any libvirt URI, e.g. `qemu+ssh://root@host2/system` |
| `BIND` | `0.0.0.0:8080` | Use `127.0.0.1:8080` behind a reverse proxy |
| `RUN_AS` | `virtdeck` | The service starts as root only to read the config, then drops to this user |
| `CERTFILE` / `KEYFILE` | — | Built-in HTTPS; also turns on Secure cookies |
| `SECURE_COOKIES` | `0` | Set to `1` when a TLS reverse proxy sits in front |
| `THREADS` | `32` | Each open console uses one thread |
| `HOSTNET` | `1` | Host network management (root helper). `0` = read-only page |

### TLS

Quick self-signed setup:

```sh
mkdir -p /etc/virtdeck/tls && cd /etc/virtdeck/tls
openssl req -x509 -newkey rsa:3072 -nodes -days 825 -subj "/CN=$(hostname)" -keyout key.pem -out cert.pem
chown root:virtdeck key.pem cert.pem && chmod 640 key.pem
# then set CERTFILE/KEYFILE in virtdeck.conf and restart
```

Behind nginx, proxy WebSockets for `/ws/` too:

```nginx
location / {
    proxy_pass http://127.0.0.1:8080;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_read_timeout 1d;
    client_max_body_size 0;          # ISO uploads
    proxy_request_buffering off;
}
```

## Notes and troubleshooting

- **"Cannot connect to qemu:///system"** — check that libvirtd is running and that `id virtdeck` shows the `libvirt` group. Restart libvirtd after the installer changes `libvirtd.conf`.
- **No IP shown for a VM** — addresses come from the libvirt DHCP lease table or the QEMU guest agent. Install `qemu-guest-agent` in the guest for bridged NICs.
- **Bridge networking** — create the host bridge (`br0`) in your distro's network config first (`/etc/network/interfaces` on Alpine, etc.), then add a "Bridge" network or choose "Host bridge br0" in the wizard.
- **UEFI** needs OVMF (`ovmf` on Alpine, `edk2-ovmf` on Void and Artix); the installer adds it.
- **Snapshots** need qcow2 disks. Internal snapshots of UEFI guests require a recent libvirt.
- **Windows guests** use SATA and e1000e so they install without extra drivers. Switch to virtio later via the XML tab once the virtio-win drivers are installed.
- **Bonds/VLANs need kernel modules** `bonding` and `8021q` (loaded and persisted by the installer). Alpine needs the full `iproute2` package; busybox `ip` lacks bond and JSON support.
- On runit and s6 there's no strict ordering against libvirtd at boot. VMs set to autostart on a VirtDeck bridge could start before it exists; Void's stage-1 hook avoids this.
- Only one gunicorn worker is used on purpose: download jobs and CPU% samples are kept in memory.

## Uninstall

```sh
sudo ./uninstall.sh           # keeps /etc/virtdeck
sudo ./uninstall.sh --purge   # also removes config and the virtdeck user
```

VMs, disks, networks, pools and libvirt itself are never touched.

## Development

```sh
pip install flask flask-sock gunicorn libvirt-python
echo 'LIBVIRT_URI=test:///default' > dev.conf
VIRTDECK_CONFIG=dev.conf VIRTDECK_NEW_PASSWORD=devpass123 python -m virtdeck.passwd admin
VIRTDECK_CONFIG=dev.conf gunicorn --threads 16 -b 127.0.0.1:8080 virtdeck.app:app
```

`test:///default` is libvirt's built-in mock hypervisor: you can click through everything without KVM.

## Layout

```
virtdeck/
  app.py        Flask routes, auth, WebSocket→VNC proxy
  virt.py       libvirt wrapper (domains, snapshots, storage, networks, XML generation)
  run.py        service launcher: starts the network helper, drops privileges, execs gunicorn
  hostnet.py    host network model: live state, validation, ip-command planner, export
  netd.py       root network helper: apply / confirm / auto-rollback, boot apply
  passwd.py     virtdeck-passwd
  templates/    login + app shell
  static/       app.js, style.css, vendored noVNC 1.5 (MPL-2.0)
init/           openrc, runit, s6, dinit service files (+ virtdeck-net boot hooks)
install.sh      installer for Alpine / Void / Artix
uninstall.sh
```

License: MIT for VirtDeck. noVNC is MPL-2.0 (see `static/vendor/novnc/LICENSE.txt`).
