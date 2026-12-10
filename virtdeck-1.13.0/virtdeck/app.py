"""VirtDeck — a lightweight web UI for KVM/libvirt on non-systemd distros."""
from __future__ import annotations

import functools
import hmac
import json
import os
import secrets
import select
import socket
import threading
import time

from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for
from flask_sock import Sock
from werkzeug.security import check_password_hash

from . import hostnet, k8s, netd
from .hostnet import NetError
from . import __version__
from .config import load_config
from .virt import Virt, VirtError



def create_app() -> Flask:
    cfg = load_config()
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=cfg["SECRET_KEY"] or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=cfg["SECURE_COOKIES"] == "1",
        PERMANENT_SESSION_LIFETIME=60 * 60 * 12,
        SOCK_SERVER_OPTIONS={"ping_interval": 25},
    )
    if not cfg["PASSWORD_HASH"]:
        app.logger.warning("No PASSWORD_HASH configured — run `virtdeck-passwd` to set one. Login is disabled.")
    virt = Virt(cfg["LIBVIRT_URI"])
    clusters = k8s.Clusters(virt, cfg)
    sock = Sock(app)
    failed: dict[str, list[float]] = {}

    # ------------------------------------------------------------- helpers
    def api(fn):
        @functools.wraps(fn)
        def wrapper(*a, **kw):
            if not session.get("user"):
                return jsonify(error="Not authenticated"), 401
            if request.method not in ("GET", "HEAD") and request.headers.get("X-VirtDeck") != "1":
                return jsonify(error="Missing CSRF header"), 403
            try:
                res = fn(*a, **kw)
            except VirtError as e:
                return jsonify(error=str(e), code=e.code), 400
            except (ValueError, KeyError, TypeError) as e:
                return jsonify(error=f"Bad request: {e}"), 400
            if res is None:
                return jsonify(ok=True)
            if isinstance(res, Response):
                return res
            return jsonify(res)
        return wrapper

    def body() -> dict:
        return request.get_json(silent=True) or {}

    # ---------------------------------------------------------------- auth
    @app.get("/login")
    def login_page():
        return render_template("login.html", version=__version__, configured=bool(cfg["PASSWORD_HASH"]))

    @app.post("/login")
    def login():
        ip = request.remote_addr or "?"
        recent = [t for t in failed.get(ip, []) if time.time() - t < 300]
        failed[ip] = recent
        if len(recent) >= 8:
            return render_template("login.html", error="Too many attempts. Try again in a few minutes.",
                                   version=__version__, configured=True), 429
        user = request.form.get("username", "")
        pw = request.form.get("password", "")
        ok = (cfg["PASSWORD_HASH"]
              and hmac.compare_digest(user, cfg["USERNAME"])
              and check_password_hash(cfg["PASSWORD_HASH"], pw))
        if not ok:
            failed[ip].append(time.time())
            time.sleep(0.6)
            return render_template("login.html", error="Invalid username or password",
                                   version=__version__, configured=bool(cfg["PASSWORD_HASH"])), 401
        session.clear()
        session.permanent = True
        session["user"] = user
        return redirect(url_for("index"))

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login_page"))

    @app.get("/")
    def index():
        if not session.get("user"):
            return redirect(url_for("login_page"))
        return render_template("index.html", version=__version__, user=session["user"])

    # ---------------------------------------------------------------- host
    @app.get("/api/host")
    @api
    def host():
        return virt.host()

    @app.get("/api/overview")
    @api
    def overview():
        return {"host": virt.host(), "domains": virt.domains()}

    # ------------------------------------------------------------- domains
    @app.get("/api/domains")
    @api
    def domains():
        return virt.domains()

    @app.post("/api/domains")
    @api
    def domain_create():
        return {"uuid": virt.create_domain(body())}

    @app.get("/api/domains/<ident>")
    @api
    def domain_get(ident):
        return virt.domain(ident)

    @app.delete("/api/domains/<ident>")
    @api
    def domain_delete(ident):
        virt.delete(ident, request.args.get("storage") == "1")

    @app.post("/api/domains/<ident>/action/<action>")
    @api
    def domain_action(ident, action):
        return virt.action(ident, action)

    @app.post("/api/domains/<ident>/resources")
    @api
    def domain_resources(ident):
        b = body()
        virt.update_resources(ident, b.get("vcpus"), b.get("memory"))

    @app.post("/api/domains/<ident>/media")
    @api
    def domain_media(ident):
        """Insert or eject a disc. Body: target, path (empty = eject),
        scope (auto|live|config), force (eject even if the guest locked the tray)."""
        b = body()
        return virt.change_media(ident, b["target"], b.get("path") or None,
                                 b.get("scope") or "auto", bool(b.get("force")))

    @app.post("/api/domains/<ident>/media/eject-all")
    @api
    def domain_eject_all(ident):
        b = body()
        return virt.eject_all(ident, b.get("scope") or "auto", bool(b.get("force")))

    @app.post("/api/isolib/eject")
    @api
    def isolib_eject():
        """Eject one ISO from every machine that has it inserted."""
        b = body()
        return virt.eject_iso_everywhere(b["path"], b.get("scope") or "auto", bool(b.get("force")))

    # ----------------------------------------------------------------- USB
    @app.get("/api/nic-sources")
    @api
    def nic_sources():
        return virt.nic_sources()

    @app.post("/api/domains/<ident>/nics")
    @api
    def nic_add(ident):
        return virt.nic_add(ident, body())

    @app.put("/api/domains/<ident>/nics/<mac>")
    @api
    def nic_update(ident, mac):
        return virt.nic_update(ident, mac, body())

    @app.delete("/api/domains/<ident>/nics/<mac>")
    @api
    def nic_remove(ident, mac):
        return virt.nic_remove(ident, mac, request.args.get("scope", "auto"))

    @app.get("/api/host/nics")
    @api
    def host_nics():
        return virt.host_nics()

    # ---------------------------------------------------------- kubernetes
    def download(data, filename: str, mime: str = "application/octet-stream"):
        return Response(data, mimetype=mime, headers={
            "Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"})

    @app.get("/api/k8s")
    @api
    def k8s_info():
        return clusters.info()

    @app.post("/api/k8s/clusters")
    @api
    def k8s_create():
        return clusters.create(body())

    @app.get("/api/k8s/clusters/<name>")
    @api
    def k8s_detail(name):
        return clusters.detail(name)

    @app.get("/api/k8s/clusters/<name>/log")
    @api
    def k8s_log(name):
        return clusters.log(name, int(request.args.get("offset", 0)))

    @app.post("/api/k8s/clusters/<name>/scale")
    @api
    def k8s_scale(name):
        return clusters.scale(name, body().get("workers"))

    @app.post("/api/k8s/clusters/<name>/retry")
    @api
    def k8s_retry(name):
        return clusters.retry(name)

    @app.delete("/api/k8s/clusters/<name>")
    @api
    def k8s_destroy(name):
        if request.args.get("forget") == "1":
            clusters.forget(name)
            return None
        return clusters.destroy(name)

    @app.get("/api/k8s/clusters/<name>/kubeconfig")
    @api
    def k8s_kubeconfig(name):
        return download(clusters.kubeconfig(name), f"{name}.kubeconfig", "application/yaml")

    @app.get("/api/k8s/clusters/<name>/ssh-key")
    @api
    def k8s_ssh_key(name):
        return download(clusters.ssh_private_key(name), f"{name}-id_ed25519")

    @app.get("/api/k8s/clusters/<name>/project.zip")
    @api
    def k8s_project(name):
        return download(clusters.project_zip(name), f"{name}-opentofu.zip", "application/zip")

    # Nodes report bootstrap progress here. Not a user session: authenticated by the
    # per-cluster token that VirtDeck put into the node's cloud-init.
    @app.post("/api/k8s/report/<name>")
    def k8s_report(name):
        try:
            clusters.report(name, request.headers.get("X-VirtDeck-Report", ""), request.get_json(silent=True) or {})
        except PermissionError:
            return jsonify(error="forbidden"), 403
        except VirtError as e:
            return jsonify(error=str(e)), 404
        return jsonify(ok=True)

    @app.get("/api/usb")
    @api
    def usb_list():
        return virt.usb_devices()

    @app.post("/api/domains/<ident>/usb")
    @api
    def domain_usb_attach(ident):
        """Share a host USB device with a machine. Body: vendor, product, [bus, device],
        scope (auto|live|config), move (take it from the running machine that has it)."""
        return virt.usb_attach(ident, body())

    @app.post("/api/domains/<ident>/usb/detach")
    @api
    def domain_usb_detach(ident):
        return virt.usb_detach(ident, body())

    @app.post("/api/domains/<ident>/clone")
    @api
    def domain_clone(ident):
        return {"uuid": virt.clone(ident, body()["name"])}

    @app.get("/api/domains/<ident>/settings")
    @api
    def domain_settings(ident):
        return virt.get_settings(ident)

    @app.put("/api/domains/<ident>/settings")
    @api
    def domain_settings_put(ident):
        return virt.set_settings(ident, body())

    @app.get("/api/domains/<ident>/xml")
    @api
    def domain_xml(ident):
        return {"xml": virt.get_xml(ident)}

    @app.put("/api/domains/<ident>/xml")
    @api
    def domain_xml_put(ident):
        virt.set_xml(ident, body()["xml"])

    @app.get("/api/domains/<ident>/snapshots")
    @api
    def snaps(ident):
        return virt.snapshots(ident)

    @app.post("/api/domains/<ident>/snapshots")
    @api
    def snap_create(ident):
        b = body()
        virt.snapshot_create(ident, b["name"], b.get("description", ""))

    @app.post("/api/domains/<ident>/snapshots/<name>/revert")
    @api
    def snap_revert(ident, name):
        virt.snapshot_revert(ident, name)

    @app.delete("/api/domains/<ident>/snapshots/<name>")
    @api
    def snap_delete(ident, name):
        virt.snapshot_delete(ident, name)

    # ------------------------------------------------------------- storage
    @app.get("/api/pools")
    @api
    def pools():
        return virt.pools()

    @app.post("/api/pools")
    @api
    def pool_create():
        b = body()
        virt.pool_create_dir(b["name"], b["path"])

    @app.post("/api/pools/<name>/action/<action>")
    @api
    def pool_action(name, action):
        virt.pool_action(name, action)

    @app.get("/api/pools/<name>/volumes")
    @api
    def volumes(name):
        return virt.volumes(name)

    @app.post("/api/pools/<name>/volumes")
    @api
    def volume_create(name):
        b = body()
        return {"path": virt.volume_create(name, b["name"], b["size"], b.get("format", "qcow2"))}

    @app.delete("/api/pools/<name>/volumes/<vol>")
    @api
    def volume_delete(name, vol):
        virt.volume_delete(name, vol)

    @app.post("/api/pools/<name>/volumes/<vol>/resize")
    @api
    def volume_resize(name, vol):
        virt.volume_resize(name, vol, body()["size"])

    @app.put("/api/pools/<name>/upload")
    @api
    def volume_upload(name):
        size = request.content_length
        if not size:
            raise VirtError("Content-Length required")
        vol = request.args["name"]
        stream = request.stream

        def chunks():
            remaining = size
            while remaining > 0:
                b = stream.read(min(1024 * 1024, remaining))
                if not b:
                    break
                remaining -= len(b)
                yield b
        return {"path": virt.volume_upload(name, vol, size, chunks())}

    @app.post("/api/pools/<name>/download")
    @api
    def volume_download(name):
        b = body()
        return {"job": virt.start_download(name, b.get("name", "").strip(), b["url"].strip())}

    @app.get("/api/jobs")
    @api
    def jobs():
        return sorted(virt.jobs.values(), key=lambda j: j["started"], reverse=True)

    @app.delete("/api/jobs/<job_id>")
    @api
    def job_clear(job_id):
        j = virt.jobs.get(job_id)
        if j and j["status"] != "running":
            virt.jobs.pop(job_id, None)

    @app.get("/api/isos")
    @api
    def isos():
        return virt.isos()

    @app.get("/api/isolib")
    @api
    def isolib():
        return virt.iso_library()

    @app.post("/api/isolib/folders")
    @api
    def isolib_add():
        b = body()
        return {"pool": virt.iso_folder_add(b.get("path", ""), bool(b.get("create")))}

    @app.delete("/api/isolib/folders/<pool>")
    @api
    def isolib_remove(pool):
        virt.iso_folder_remove(pool)

    # ------------------------------------------------------------ networks
    @app.get("/api/networks")
    @api
    def networks():
        return virt.networks()

    @app.post("/api/networks")
    @api
    def network_create():
        b = body()
        virt.network_create(b["name"], b.get("mode", "nat"), b.get("cidr"), b.get("bridge"))

    @app.post("/api/networks/<name>/action/<action>")
    @api
    def network_action(name, action):
        virt.network_action(name, action)

    @app.get("/api/networks/<name>/leases")
    @api
    def network_leases(name):
        return virt.network_leases(name)

    # -------------------------------------------------------- host network
    def netd_call(req, timeout=120):
        try:
            return netd.call(req, timeout)
        except NetError as e:
            raise VirtError(str(e)) from e

    @app.get("/api/hostnet")
    @api
    def hostnet_state():
        try:
            state = hostnet.read_state()
        except NetError as e:
            raise VirtError(str(e)) from e
        try:
            status = netd.call({"op": "status"}, 10)
            status["available"] = True
        except NetError as e:
            status = {"available": False, "reason": str(e), "committed": None, "pending": None}
        try:
            libvirt_bridges = {n["bridge"]: n["name"] for n in virt.networks() if n.get("bridge")}
        except VirtError:
            libvirt_bridges = {}
        for l in state["links"]:
            if l["name"] in libvirt_bridges:
                l["libvirt_network"] = libvirt_bridges[l["name"]]
        return {**state, **status}

    @app.post("/api/hostnet/plan")
    @api
    def hostnet_plan():
        return netd_call({"op": "plan", "config": body().get("config")}, 30)

    @app.post("/api/hostnet/apply")
    @api
    def hostnet_apply():
        b = body()
        return netd_call({"op": "apply", "config": b.get("config"), "timeout": b.get("timeout", 90)})

    @app.post("/api/hostnet/confirm")
    @api
    def hostnet_confirm():
        return netd_call({"op": "confirm"}, 30)

    @app.post("/api/hostnet/rollback")
    @api
    def hostnet_rollback():
        return netd_call({"op": "rollback"})

    @app.post("/api/hostnet/export")
    @api
    def hostnet_export():
        b = body()
        try:
            live = hostnet.read_state()
            cfg = hostnet.normalize(b.get("config") or {"interfaces": []}, live, b.get("config"))
            text = hostnet.export_ifupdown(cfg) if b.get("format") == "ifupdown" else hostnet.export_shell(cfg, live)
        except NetError as e:
            raise VirtError(str(e)) from e
        return {"text": text}

    @app.get("/api/hostnet/bridges")
    @api
    def hostnet_bridges():
        try:
            return [l["name"] for l in hostnet.read_state()["links"]
                    if l["kind"] == "bridge" and not l["protected"]]
        except NetError:
            return []

    # ------------------------------------------------------------- terminal
    # A console login on the host, in the browser (like Cockpit's Terminal, without SSH).
    # The root helper runs login(1) on a fresh pty and passes us the pty master; the user
    # signs in with a system account, so the web app itself never gains privileges.
    def terminal_enabled() -> bool:
        return (cfg.get("TERMINAL") or "login").strip().lower() not in ("off", "no", "false", "0")

    def same_origin() -> bool:
        """Browsers send Origin on WebSocket handshakes; refuse other sites (CSWSH)."""
        from urllib.parse import urlparse
        o = request.headers.get("Origin")
        return bool(o) and urlparse(o).netloc == request.host

    @app.get("/api/terminal")
    @api
    def terminal_info():
        return {"enabled": terminal_enabled(), "login": netd.login_binary() is not None}

    @sock.route("/ws/terminal")
    def terminal(ws):
        if not session.get("user"):
            ws.close(reason=1008, message="Not authenticated")
            return
        if not same_origin():
            ws.close(reason=1008, message="Cross-origin request refused")
            return
        if not terminal_enabled():
            ws.close(reason=1008, message="The terminal is turned off (TERMINAL=off)")
            return
        try:
            rows, cols = int(request.args.get("rows", 24)), int(request.args.get("cols", 80))
            pid, fd = netd.open_terminal(rows, cols, request.remote_addr or "", session["user"])
        except (NetError, OSError, ValueError) as e:
            ws.send(json.dumps({"type": "error", "message": str(e)}))
            ws.close(reason=1011, message=str(e)[:120])
            return
        stop = threading.Event()

        def pump_pty_to_ws():
            try:
                while not stop.is_set():
                    r, _, _ = select.select([fd], [], [], 0.5)
                    if not r:
                        continue
                    try:
                        data = os.read(fd, 65536)
                    except OSError:  # EIO: the session ended
                        break
                    if not data:
                        break
                    ws.send(data)
                ws.send(json.dumps({"type": "exit"}))
            except Exception:  # noqa: BLE001 — browser went away
                pass
            finally:
                stop.set()

        threading.Thread(target=pump_pty_to_ws, daemon=True, name=f"term-{pid}").start()
        try:
            while not stop.is_set():
                msg = ws.receive(timeout=1)
                if msg is None:
                    continue
                if isinstance(msg, str):  # control message
                    try:
                        m = json.loads(msg)
                    except ValueError:
                        continue
                    if m.get("type") == "resize":
                        netd._set_winsize(fd, m.get("rows"), m.get("cols"))
                    continue
                view = memoryview(msg)
                while view:
                    n = os.write(fd, view)
                    view = view[n:]
        except Exception:  # noqa: BLE001
            pass
        finally:
            stop.set()
            try:
                os.close(fd)  # hang-up for the session
            except OSError:
                pass
            try:
                netd.call({"op": "terminal-close", "pid": pid}, 10)
            except NetError:
                pass

    # ------------------------------------------------------------- console
    @sock.route("/ws/console/<ident>")
    def console(ws, ident):
        if not session.get("user"):
            ws.close(reason=1008, message="Not authenticated")
            return
        try:
            host, port = virt.vnc_target(ident)
            tcp = socket.create_connection((host, port), timeout=10)
            tcp.settimeout(None)
        except (VirtError, OSError) as e:
            ws.close(reason=1011, message=str(e)[:120])
            return
        stop = threading.Event()

        def pump_tcp_to_ws():
            try:
                while not stop.is_set():
                    data = tcp.recv(65536)
                    if not data:
                        break
                    ws.send(data)
            except Exception:  # noqa: BLE001
                pass
            finally:
                stop.set()
                try:
                    ws.close()
                except Exception:  # noqa: BLE001
                    pass

        t = threading.Thread(target=pump_tcp_to_ws, daemon=True)
        t.start()
        try:
            while not stop.is_set():
                data = ws.receive(timeout=1)
                if data is None:
                    continue
                if isinstance(data, str):
                    data = data.encode()
                tcp.sendall(data)
        except Exception:  # noqa: BLE001
            pass
        finally:
            stop.set()
            try:
                tcp.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            tcp.close()

    @app.after_request
    def headers(resp):
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    return app


app = create_app()
