# VirtDeck

![VirtDeck dashboard](docs/screenshots/overview.png)

A lightweight, modern web UI for managing KVM/libvirt virtual machines on Linux, with or without systemd:

| Distro | Init system |
|---|---|
| **Debian, Ubuntu** (and derivatives such as Mint) | systemd |
| **Fedora, RHEL, Rocky, AlmaLinux** | systemd |
| **Arch** (and EndeavourOS, Manjaro…) | systemd |
| **openSUSE** Tumbleweed / Leap *(best effort)* | systemd |
| **Alpine** | OpenRC |
| **Void** | runit |
| **Artix** | OpenRC, runit, s6, dinit |
| **Devuan** | OpenRC |

Flask + libvirt-python on the backend; a dependency-free single-page app on the frontend; a vendored noVNC for the in-browser console. No Node, no build step, no CDN — it works on air-gapped hosts.

## Screenshots

| | |
|:---:|:---:|
| <img src="docs/screenshots/machines.png" alt="Machines list with live CPU and DHCP addresses"><br>**Machines.** State, live CPU, addresses and quick actions | <img src="docs/screenshots/vm-detail.png" alt="Machine detail page"><br>**Machine detail.** Disks, CD media, network, USB |
| <img src="docs/screenshots/console.png" alt="In-browser VNC console"><br>**Console.** noVNC over an authenticated, TLS-secured WebSocket | <img src="docs/screenshots/new-vm.png" alt="New machine wizard"><br>**New machine.** ISO location picker, presets, BIOS/UEFI |
| <img src="docs/screenshots/storage.png" alt="Storage and ISO library"><br>**Storage.** ISO library across folders, pools, volumes | <img src="docs/screenshots/snapshots.png" alt="Snapshots"><br>**Snapshots.** Take, revert, delete |
| <img src="docs/screenshots/host-network.png" alt="Host network page"><br>**Host network.** Bridges, bonds, VLANs with auto-rollback | <img src="docs/screenshots/bond-lacp.png" alt="LACP bond editor"><br>**LACP bond.** 802.3ad with rate and hash policy |
| <img src="docs/screenshots/machines-light.png" alt="Light theme"><br>**Light theme** | |

<sub>Screenshots are from a demo host running VirtDeck 1.6.0 with QEMU 8.2 / libvirt 10.</sub>

## Features

- **Dashboard** — host CPU and memory, KVM availability, running machines with live CPU%, and a **network interfaces** table: every host NIC with driver (e.g. `ixgbe`), link speed, addresses, bridge/bond membership and live RX/TX rates
- **Machines** — start, shut down, reboot, pause/resume, force reset/off, autostart, clone, delete (optionally with disks)
- **Reliable reboot/shutdown** — tries the guest agent, then ACPI, then Ctrl+Alt+Del, and tells you whether the guest actually responded. Guests that ignore it get a one-click Force, or are forced automatically if you opt in per VM.
- **ISO library** — point VirtDeck at any folder that holds ISOs (download dirs, NFS mounts…). Files copied in by hand show up automatically. The wizard and "Change media" let you pick by location or type any path on the host.
- **New-machine wizard** — ISO location + image picker, vCPU/RAM sliders, disk size and pool, network, BIOS or UEFI, Linux/Windows presets (virtio vs. SATA/e1000e + Hyper-V enlightenments)
- **Console** — noVNC over an authenticated WebSocket proxy; Ctrl+Alt+Del, type-text, scale/1:1, fullscreen. VNC only ever listens on 127.0.0.1.
- **Snapshots** — take, revert, delete
- **Flexible ISO ejecting** — one-click **Eject** on every CD drive, with *now and after restart*, *now only* or *after restart only*, **Force** for guests that locked the drive, **Eject all** per machine, **eject one ISO from every machine** that has it, and an optional one-shot **auto-eject when the installer reboots**
- **USB sharing** — pass host USB devices through to machines: hot-plug into a running guest, save the assignment so it comes back after a restart, see which machine holds each device, and take a device over from another running machine
- **Kubernetes clusters** — complete kubeadm clusters (1 or 3 control planes, any number of workers, Calico/Flannel) built with OpenTofu on libvirt; kubeconfig download, scaling, live progress
- **Network interfaces per machine** — add, edit or remove NICs after creation: virtual network, host bridge or direct macvtap (bridge/vepa/private/passthrough), model, MAC, virtio multiqueue and link up/down ("unplug the cable"). Applies *now and after restarts*, *now only* or *after the next restart only*.
- **Settings** — change vCPU/RAM, swap or eject CD media, and edit the raw domain XML
- **Storage** — pools (create dir pools, start/stop/autostart), volumes (create qcow2/raw, resize, delete), **upload ISOs from the browser** or have the **server download an ISO from a URL** with progress
- **Virtual networks** — libvirt NAT, isolated, routed or host-bridge networks; DHCP leases
- **Host network** — create **bridges**, **bonds** (LACP/802.3ad, active-backup, balance-alb/tlb/xor/rr) and **VLANs**, and set static/DHCP/SLAAC addressing, gateways, DNS and MTU on the host. Changes apply live and **roll back automatically unless you confirm them**. They're re-applied at boot under every init system.
- Dark and light themes, works on mobile

## Install

```sh
git clone https://github.com/strldd/virtdeck.git
cd virtdeck/virtdeck
sudo ./install.sh            # doas ./install.sh on Alpine
sudo ./install.sh --plan     # just show what it would install and enable
```

The installer:

1. Detects the distro and the running init (systemd / OpenRC / runit / s6 / dinit).
2. Installs libvirt, QEMU, OVMF, dnsmasq, a DHCP client and the Python libvirt bindings from the distro repos with apt, dnf, pacman, zypper, apk or xbps. On Artix it also installs the matching `libvirt-<init>` and `dbus-<init>` service packages. On Debian/Ubuntu, config files you've edited (e.g. `qemu.conf`) are kept, never replaced.
3. Loads `kvm`, `kvm_intel`/`kvm_amd`, `tun` and `vhost_net`, and makes them persistent.
4. Grants the `virtdeck` service account access to libvirt:
   - **systemd:** a polkit rule that allows only the `virtdeck` user (`/etc/polkit-1/rules.d/50-virtdeck.rules`). `libvirtd.conf` is left untouched. Under socket activation the libvirt socket is often world-accessible and relies on polkit, so turning auth off there would open libvirt to every local user.
   - **other inits:** lets the `libvirt` group use the libvirt socket (`unix_sock_group`, `0770`, `auth_unix_rw = "none"`). The original file is backed up to `libvirtd.conf.virtdeck.bak`.
5. Enables libvirt:
   - **systemd:** uses the modular daemons (`virtqemud`, `virtnetworkd`, `virtstoraged`, … via socket activation, as on Fedora/Arch) unless `libvirtd` is already in use (Debian/Ubuntu).
   - **other inits:** `virtlogd`, `virtlockd` and `libvirtd`.

   It then creates the `default` NAT network plus the `default` (images) and `isos` storage pools if they are missing, and checks that the `virtdeck` account can really connect.
6. Installs VirtDeck to `/opt/virtdeck` (a venv that reuses the system libvirt bindings), creates the unprivileged `virtdeck` user in the `libvirt` group, and sets the admin password.
7. Installs and starts the service for your init system (`virtdeck.service` and `virtdeck-net.service` on systemd). If firewalld or ufw is active, it opens the UI port (skip with `--no-firewall`).

Then open **`https://<server>:9090`** and sign in as `admin`. The UI uses a self-signed certificate by default, so your browser warns once. Compare the SHA-256 fingerprint it shows with the one the installer printed, then accept it.

Non-interactive install:

```sh
sudo VIRTDECK_PASSWORD='s3cret-pass' ./install.sh --yes                       # https on port 9090
sudo ./install.sh --yes --bind 0.0.0.0:8443                                     # another port
```

Other flags: `--no-packages` (you manage packages yourself), `--no-libvirt-cfg` (don't change libvirt access settings), `--no-firewall` and `--plan`.

## Managing the service

| Init | Commands | Logs |
|---|---|---|
| systemd | `systemctl restart virtdeck` · `systemctl status virtdeck` | `journalctl -u virtdeck` |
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

- **NetworkManager** (Fedora, RHEL, desktops): VirtDeck marks the interfaces it configures as unmanaged, right away and persistently in `/etc/NetworkManager/conf.d/90-virtdeck.conf`. NetworkManager therefore won't fight over bridge ports or bond members. They're handed back if you remove them from VirtDeck or roll back.
- **systemd-networkd / netplan** (Ubuntu Server, Arch): the same, via `/etc/systemd/network/00-virtdeck-unmanaged.network` (`Unmanaged=yes`). It sorts before netplan's generated files, so it takes precedence.
- **systemd-resolved:** DNS servers set on a static interface are applied with `resolvectl` instead of overwriting the `/etc/resolv.conf` symlink.
- **DHCP on VirtDeck interfaces** runs in its own transient unit (`virtdeck-dhcp-<iface>.service`), so restarting VirtDeck doesn't drop leases.
- **Boot order:** `virtdeck-net.service` runs before `network-pre.target` and libvirt, and waits up to 30 s for NICs that udev is still naming.

- NICs that become bond/bridge members have their DHCP clients stopped. If `/etc/dhcpcd.conf` exists, VirtDeck keeps a marked `denyinterfaces` block in it so dhcpcd leaves them alone.
- On Alpine, remove or comment out a NIC's stanza in `/etc/network/interfaces` once it's part of a VirtDeck bridge or bond. Otherwise `networking` will run DHCP on it at boot before VirtDeck enslaves it.
- Prefer the distro's own tooling? **Export** produces ifupdown-ng config (Alpine `/etc/network/interfaces`) or a plain `ip` shell script.
- Disable the feature entirely with `HOSTNET=0` in the config.

## Configuration — `/etc/virtdeck/virtdeck.conf`

| Key | Default | Notes |
|---|---|---|
| `LIBVIRT_URI` | `qemu:///system` | Any libvirt URI, e.g. `qemu+ssh://root@host2/system` |
| `BIND` | `0.0.0.0:9090` | Use `127.0.0.1:9090` (with `TLS=off`) behind a reverse proxy. `--bind` on the installer sets it. |
| `RUN_AS` | `virtdeck` | The service starts as root only to read the config, then drops to this user |
| `TLS` | `self-signed` | `self-signed`: generated and auto-renewed in `/etc/virtdeck/tls`. `off`: plain HTTP. |
| `CERTFILE` / `KEYFILE` | — | Your own certificate (e.g. Let's Encrypt). Takes precedence over the self-signed one. |
| `SECURE_COOKIES` | `0` | Automatic with VirtDeck's own TLS. Set `1` when a TLS reverse proxy sits in front. |
| `THREADS` | `32` | Each open console uses one thread |
| `HOSTNET` | `1` | Host network management (root helper). `0` = read-only page |

### TLS (HTTPS by default)

On first start VirtDeck generates a **self-signed certificate** in `/etc/virtdeck/tls/`. It's created as root before privileges are dropped; the key is readable only by root and the `virtdeck` group. It's an EC P-256 key with a TLS server certificate covering the hostname, `localhost` and every host IP. VirtDeck renews it automatically when fewer than 30 days remain. Session cookies are marked `Secure` automatically.

```sh
/opt/virtdeck/venv/bin/python -m virtdeck.tls          # show certificate, expiry, fingerprint
/opt/virtdeck/venv/bin/python -m virtdeck.tls --renew  # new certificate (e.g. after adding an IP), then restart
```

Use your own certificate instead by setting `CERTFILE=` and `KEYFILE=` (make the key readable by group `virtdeck`). For plain HTTP set `TLS=off`.

**Upgrading from ≤ 1.4:** the installer switches existing installs to HTTPS. It also moves them from the old default port 8080 to 9090. A port you chose yourself is kept. Installs bound to `127.0.0.1` (i.e. behind a reverse proxy) are kept on plain HTTP (`TLS=off`) so the proxy keeps working.

**Port 9090 is also Cockpit's default port.** If `cockpit.socket` is enabled, the installer warns; pick another port with `--bind 0.0.0.0:<port>`.

Behind nginx, proxy WebSockets for `/ws/` too:

```nginx
location / {
    proxy_pass http://127.0.0.1:9090;    # with BIND=127.0.0.1:9090 and TLS=off
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_read_timeout 1d;
    client_max_body_size 0;          # ISO uploads
    proxy_request_buffering off;
}
```

## Reboot and shutdown

libvirt's reboot/shutdown only *ask* the guest. Guests that don't handle the ACPI power button silently ignore that request. These include installers, live ISOs, and minimal Alpine/Void installs without `acpid`. VirtDeck therefore drives the request and watches libvirt events:

1. **QEMU guest agent**, if it runs in the guest. The agent acknowledges the request.
2. **ACPI power button**.
3. **Ctrl+Alt+Del** after 20s, reboot only and never for Windows. busybox init, runit, sysvinit and systemd all reboot cleanly on it, even without acpid.
4. If nothing happened by the timeout (default 90s), you get a *"guest didn't respond"* banner with **Force reset / Force off**. Alternatively, set the VM to force automatically under **Settings → Power**; this can also be chosen in the New-machine wizard.

Forcing also clears libvirt's stale "reboot pending" flag. Without that, a guest that later powers itself off would reboot instead. For the smoothest experience, install `qemu-guest-agent` (or at least `acpid`) in your guests. Settings are stored in the domain XML (`<metadata>`), so they survive VirtDeck reinstalls.

## ISO library

**Storage → Add ISO folder** (or *Add ISO folder…* inside the New-machine wizard) registers any host folder as an autostarted libvirt `dir` pool. Nothing is copied, and removing a folder from the library never deletes files. VirtDeck lists ISOs from libvirt *and* by scanning the folder directly. So images you `scp` in appear immediately, and a pool refresh error (e.g. an unreadable file on an NFS share) is shown instead of silently hiding new images. Detection uses the file's actual format, so hybrid ISOs named `.img` count too. In the wizard you can also choose **Enter a path on the host…** for a one-off ISO anywhere on the server.

## Kubernetes

**Kubernetes** in the sidebar builds complete kubeadm clusters on this host with OpenTofu and the
[dmacvicar/libvirt](https://github.com/dmacvicar/terraform-provider-libvirt) provider (0.9.x).

**Setup:** re-run the installer with `sudo ./install.sh --with-k8s`. It installs OpenTofu (the distro package on Alpine, Arch and Void; elsewhere the official release, checksum-verified, into `/usr/local/bin`) and `ssh-keygen`. Your settings are kept. The host needs internet access: OpenTofu downloads the provider, and the nodes install packages and pull container images.

**New cluster** asks for:
- name and Kubernetes version (1.35, 1.36 or 1.37);
- 1 control plane, or 3 for HA (a floating API address through kube-vip);
- the number of workers and the size of each machine;
- the network: a new NAT network (VirtDeck suggests a free /24) or an existing host bridge with static addresses on your LAN;
- the network plugin: Calico or Flannel;
- an optional default storage class (local-path), the storage pool and SSH keys.

**What happens:**
1. VirtDeck creates the cluster's CA, an admin client certificate, a join token and a certificate key.
2. It writes an OpenTofu project to `/var/lib/virtdeck/k8s/<name>/` and runs `tofu apply`. This creates the network, a base volume from the Ubuntu 24.04 cloud image (downloaded once and cached), one disk and cloud-init per node, and the machines.
3. On first boot each node installs containerd and kubeadm from pkgs.k8s.io. The first control plane runs `kubeadm init` and installs the network plugin; the others join as soon as the API answers.
4. Nodes report progress back to VirtDeck, shown per node with the OpenTofu log. If a node fails, its last log lines appear on the page.

**Afterwards:**
- Download the **kubeconfig** (`kubectl --kubeconfig <name>.kubeconfig get nodes`), the generated SSH key (user `ubuntu`), or the OpenTofu project.
- **Workers…** adds or removes workers. Removed nodes are deleted from Kubernetes first, then their machines.
- **Destroy** runs `tofu destroy` and removes the machines, disks and NAT network.
- The nodes are ordinary machines in VirtDeck (console, power, settings), named `<name>-cp1`, `<name>-w1`… Change their disks and networks through the Kubernetes page, not by hand, or OpenTofu's state goes stale.

**Notes:**
- Node progress reports need the cluster to reach VirtDeck's port: the NAT gateway, or the host's address on the bridge. With `BIND=127.0.0.1:…` there are no live reports, but readiness still shows from the Kubernetes API.
- The bootstrap token never expires, so workers can be added at any time. Treat the kubeconfig and the project zip as secrets.
- Versions pinned in 1.10.0: Calico v3.33.1, Flannel v0.28.11, local-path v0.0.38, kube-vip v1.3.2, OpenTofu 1.13.11.

## Network interfaces

On a machine's **Overview**, the **Network** card has **Add interface**, plus **Edit** and remove on each NIC.

- **Live (running machine):** link state, and moving to another virtual network or bridge of the same kind, apply instantly. Model, MAC, queues or changing the connection kind (e.g. network → macvtap) are saved and take effect after the next restart; the NIC shows them under *after restart*.
- **Hot-plug** on q35 machines needs a free PCIe root port. New machines get 4 spare ports. Older machines that run out get spare ports added to their configuration automatically, so hot-plug works after their next restart (the NIC is still saved).
- **Removing** a NIC from a running guest is a request the guest OS must acknowledge. If it doesn't within a few seconds, VirtDeck tells you; it goes away at the next restart.
- **Multiqueue:** for 10 GbE throughput (e.g. a firewall VM on `ixgbe` ports), use virtio with queues = number of vCPUs, and enable it in the guest (`ethtool -L eth0 combined N`; pfSense/OPNsense do it automatically).
- **macvtap note:** the host cannot reach a guest over the same physical port it uses for macvtap. Use a bridge if the host must talk to the VM on that port.

## Ejecting media

Each CD drive on a machine's **Overview** has **Eject** and (when running) a ▾ menu:

| Choice | Effect |
|---|---|
| **Eject** | Now *and* in the saved configuration (a stopped machine: just the configuration). |
| Eject now only | The running guest loses the disc; the saved config keeps it, so it returns after a restart. The drive then shows *“after a restart: …”*. |
| Eject after the next restart only | The running guest keeps the disc; the saved config is emptied. |
| Force eject | For a guest that has **locked** the drive (installers do). VirtDeck first tries politely and offers Force when libvirt reports a lock. |

*Change media* has the same *Apply* choices. **Eject all** empties every drive of one machine. On **Storage**, an ISO that sits in a drive shows a small counter; click it (or **Eject…** on the volume) to take that image out of every machine at once, e.g. before deleting it. Only the place that actually holds the image is touched.

**Auto-eject** (Settings → *Install media*, or a checkbox in the wizard) is one-shot: the next time the guest reboots or shuts down, every CD is ejected (forced) and the switch turns itself off, so the installer doesn't start again. Resets in the first 15 s after boot are ignored. Leave it off if your installer needs the disc after its first restart (some Windows setups do).

## USB sharing

**USB devices** in the sidebar lists what is plugged into the host (root hubs are hidden; tick *Show hubs* for the rest). **Share…** attaches a device to a machine; a machine's **Overview** has a *USB devices* card with **Add device** and **Detach**.

- **Apply:** *now and at every start* (default for a running, defined machine), *now only*, or *at the next start only*. A stopped machine just gets the saved assignment.
- **Saved assignments use vendor:product**, so they survive unplugging and re-plugging, and are marked `startupPolicy='optional'`: the machine still starts if the device is absent. A live hot-plug is pinned to the exact port you picked, which is how two identical devices are told apart. That port address is never saved (USB device numbers change on every re-plug).
- **Identical devices:** if several identical devices are plugged in, a saved assignment would be ambiguous and libvirt would refuse to start the machine, so VirtDeck attaches live only and tells you it didn't save.
- **One owner at a time:** a device in use by another *running* machine is refused unless you tick *Take it from …*. That machine keeps its saved setting and gets the device again only if it's free at its next start; if another machine holds it then, that start fails with libvirt's “in use” error.
- **Clone** does not copy USB assignments.
- Devices plugged in *after* a machine started are not attached automatically; use **Share…**.
- Unmount or eject a storage device inside the guest before detaching it. Don't share a disk the host has mounted.
- A machine whose USB controller is set to `none` needs `<controller type='usb' model='qemu-xhci'/>` in its XML first. Machines created by VirtDeck already have one.
- SELinux/AppArmor: libvirt labels the device node itself. On Fedora/RHEL the `virt_use_usb` boolean must be on (it is by default).

## Notes and troubleshooting

- **`The PCI controller with index='0' must be model='pcie-root'`** (1.7.0 only, when creating a machine) — fixed in 1.9.0: hot-plug ports now get explicit indexes after the machine's own devices. Nothing was created by the failed attempt; just create the machine again.
- **`Invalid address: ('9080', 8000)`** (1.7.0 and earlier) — `BIND` held a port without an address. From 1.8.0 a bare port (`BIND=9080` or `--bind 9080`) means `0.0.0.0:9080`; on older versions write `BIND=0.0.0.0:9080`.
- **systemd: "The virtdeck account can't connect"** — polkit must be running (`systemctl status polkit`); the installer adds `polkitd`/`polkit`. Check the rule with `pkcheck`, or temporarily stop `virtdeck` and run `runuser -u virtdeck -- virsh -c qemu:///system list`.
- **SELinux (Fedora/RHEL) and AppArmor (Debian/Ubuntu)** — libvirt relabels or allow-lists ISO and disk paths itself, including folders you add to the ISO library. For ISOs on NFS under SELinux, enable `setsebool -P virt_use_nfs 1`.
- **Firewall** — the installer opens the port only if firewalld or ufw is *active*. With nftables/iptables rules of your own, allow the UI port yourself.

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

## Versioning

The version lives in one place, `virtdeck/__init__.py`. It's shown next to the name in the UI and in the browser tab title, and the installer prints it. The **minor version is bumped on every change** (1.4.0 → 1.5.0 → 1.6.0 …). The patch number is reserved for hotfixes to a released version.

## Development

```sh
pip install flask flask-sock gunicorn libvirt-python
echo 'LIBVIRT_URI=test:///default' > dev.conf
VIRTDECK_CONFIG=dev.conf VIRTDECK_NEW_PASSWORD=devpass123 python -m virtdeck.passwd admin
VIRTDECK_CONFIG=dev.conf gunicorn --threads 16 -b 127.0.0.1:9090 virtdeck.app:app   # plain HTTP for development
```

`test:///default` is libvirt's built-in mock hypervisor: you can click through everything without KVM (it has no USB devices or hot-pluggable CD drives, so those features need a real host).

Run the tests with `python -m unittest discover -s tests`; they use a small fake libvirt and need neither KVM nor the libvirt bindings.

## Layout

```
virtdeck/
  app.py        Flask routes, auth, WebSocket→VNC proxy
  virt.py       libvirt wrapper (domains, snapshots, storage, networks, XML generation)
  run.py        service launcher: starts the network helper, drops privileges, execs gunicorn
  config.py     config file parsing (no side effects)
  hostnet.py    host network model: live state, validation, ip-command planner, export
  common.py     VirtError (with a machine-readable code) and live/saved scope handling
  usb.py        host USB enumeration, hot-attach/detach, conflict detection
  power.py      graceful reboot/shutdown chain, libvirt event tracking, per-VM power settings
  netd.py       root network helper: apply / confirm / auto-rollback, boot apply
  tls.py        self-signed certificate generation/renewal (python -m virtdeck.tls)
  passwd.py     virtdeck-passwd
  __init__.py   __version__ — the single source of the version number
  templates/    login + app shell
  static/       app.js, style.css, vendored noVNC 1.5 (MPL-2.0)
tests/          offline unit/API tests with a fake libvirt (python -m unittest discover -s tests)
init/           systemd units + polkit rule, openrc, runit, s6, dinit service files (+ virtdeck-net boot hooks)
install.sh      installer for Alpine / Void / Artix
uninstall.sh
```

License: MIT for VirtDeck. noVNC is MPL-2.0 (see `static/vendor/novnc/LICENSE.txt`).
