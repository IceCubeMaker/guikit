"""Talking to the outside world without ever blocking the UI: worker threads, subprocesses, Gio file
monitors and Unix sockets.  Everything reports back on the main loop, so callbacks may touch widgets.

watch/stream/jsonl_socket all return the same handle: `.cancel()` stops it, `.alive` says whether it
still runs.
"""

import json
import os
import traceback

from .base import GLib, WATCH_SKIP


def bg(fn, done=None):
    """Run fn() on a worker thread; done(result) is called on the UI thread afterwards."""
    import threading

    def work():
        try:
            res = fn()
        except Exception as e:  # noqa: BLE001 - a failed helper must not kill the window
            res = e
        if done:
            GLib.idle_add(lambda: (done(res), False)[1])

    threading.Thread(target=work, daemon=True).start()


def sh(*args, timeout=15, env=None):
    """Run a command; returns (exit code, combined output). Never raises."""
    import subprocess

    try:
        p = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            timeout=timeout,
            env=env,
            stdin=subprocess.DEVNULL,
        )
        return p.returncode, p.stdout
    except (OSError, subprocess.SubprocessError):
        return 1, ""


class _Handle:
    """What watch() / stream() / jsonl_socket() return: .cancel() stops it, `.alive` tells whether it still runs."""

    def __init__(self, cancel):
        self._cancel, self.alive = cancel, True

    def cancel(self):
        if self.alive:
            self.alive = False
            self._cancel()


def _lines(stream, on_line, on_end=None, valid=None, strip_cr=True):
    """Feed a Gio stream's lines to on_line on the main loop, then call on_end() at end of stream.

    The one subtlety, handled here so no caller has to think about it again: read_line_finish (bytes)
    returns b"" at the end of a stream *and* for an empty line, so a reader built on it never stops
    (100% CPU, on_end never called).  read_line_finish_utf8 returns None at the end instead, but raises
    on a line that is not UTF-8 -- such a line is skipped, not mistaken for the end.
    `valid()` is checked before each line and before re-arming, for readers that outlive their stream.
    """
    from gi.repository import Gio

    data = Gio.DataInputStream.new(stream)

    def read(s, res):
        if valid is not None and not valid():
            return
        try:
            line, _n = s.read_line_finish_utf8(res)
        except GLib.Error as e:
            msg = (e.message or "").lower()
            line = "" if "utf-8" in msg or "invalid" in msg else None
        except UnicodeDecodeError:
            line = ""
        if line is None:
            if on_end:
                on_end()
            return
        on_line(line.rstrip("\r") if strip_cr else line)
        if valid is not None and not valid():
            return
        s.read_line_async(GLib.PRIORITY_DEFAULT, None, read)

    data.read_line_async(GLib.PRIORITY_DEFAULT, None, read)
    return data


def watch(path, cb, debounce_ms=300, recursive=False, skip=WATCH_SKIP):
    """Call cb(paths) on the UI thread when the file or directory `path` changes: changes are collected for
    `debounce_ms` after the first one and handed over as one set of paths. recursive=True watches subdirectories
    too (new ones included, names in `skip` left out). Uses Gio file monitors (inotify), so it costs nothing while
    quiet. Returns a handle with .cancel()."""
    from gi.repository import Gio

    mons, pending, tid = {}, set(), [0]
    noise = (
        Gio.FileMonitorEvent.ATTRIBUTE_CHANGED,
        Gio.FileMonitorEvent.PRE_UNMOUNT,
        Gio.FileMonitorEvent.UNMOUNTED,
    )

    def fire():
        tid[0] = 0
        got = set(pending)
        pending.clear()
        if h.alive and got:
            cb(got)
        return False

    def changed(_m, f, other, ev):
        if not h.alive or ev in noise:
            return
        p = f.get_path()
        if (
            recursive
            and ev in (Gio.FileMonitorEvent.CREATED, Gio.FileMonitorEvent.MOVED_IN)
            and p
            and os.path.isdir(p)
        ):
            add(p)
        pending.update(x for x in (p, other.get_path() if other else None) if x)
        if not tid[0]:
            tid[0] = GLib.timeout_add(max(1, debounce_ms), fire)

    def add(d):
        if d in mons or len(mons) > 4000:
            return
        try:
            m = Gio.File.new_for_path(d).monitor(Gio.FileMonitorFlags.WATCH_MOVES, None)
        except GLib.Error:
            return
        m.connect("changed", changed)
        mons[d] = m
        if recursive and os.path.isdir(d):
            try:
                subs = [
                    e.path
                    for e in os.scandir(d)
                    if e.is_dir(follow_symlinks=False) and e.name not in skip
                ]
            except OSError:
                subs = []
            for s in subs:
                add(s)

    def cancel():
        for m in mons.values():
            m.cancel()
        mons.clear()
        if tid[0]:
            GLib.source_remove(tid[0])

    h = _Handle(cancel)
    add(os.path.abspath(path))
    h.paths = mons
    return h


def stream(argv, on_line, on_exit=None, cwd=None, env=None, stdin=False):
    """Run argv without blocking: on_line(text) for every line of output (stdout and stderr together, newline
    stripped), then on_exit(code), both on the UI thread. `env` replaces the environment (pass {**os.environ, ...}
    to extend it). Returns a handle: .write(text) (with stdin=True), .cancel() (SIGTERM), .pid."""
    from gi.repository import Gio

    flags = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE
    if stdin:
        flags |= Gio.SubprocessFlags.STDIN_PIPE
    launcher = Gio.SubprocessLauncher.new(flags)
    if cwd:
        launcher.set_cwd(str(cwd))
    if env is not None:
        launcher.set_environ([f"{k}={v}" for k, v in env.items()])
    try:
        proc = launcher.spawnv([str(a) for a in argv])
    except GLib.Error as e:
        msg = f"{argv[0]}: {e.message}"
        h = _Handle(lambda: None)
        h.alive, h.pid, h.write = False, None, lambda _t: None
        GLib.idle_add(lambda: (on_line(msg), on_exit and on_exit(127), False)[2])
        return h

    def finished(p, res):
        try:
            p.wait_finish(res)
        except GLib.Error:
            pass
        h.alive = False
        if on_exit:
            on_exit(
                p.get_exit_status()
                if p.get_if_exited()
                else 128 + (p.get_term_sig() if p.get_if_signaled() else 0)
            )

    def write(text):
        if stdin and h.alive:
            proc.get_stdin_pipe().write_all(
                text.encode() if isinstance(text, str) else text, None
            )

    h = _Handle(lambda: proc.send_signal(15))
    h.pid, h.write, h.proc = proc.get_identifier(), write, proc
    h.reader = _lines(
        proc.get_stdout_pipe(), on_line, lambda: proc.wait_async(None, finished)
    )
    return h


def jsonl_socket(path, on_msg, on_open=None, on_close=None, reconnect_ms=2000):
    """A client for a Unix socket speaking one JSON object per line: on_msg(obj) for each line that arrives,
    on_open() after every (re)connect (subscribe there), on_close() when it drops; it reconnects every
    `reconnect_ms` (0 = never). .send(obj) writes one line (dropped while disconnected, so resend in on_open).
    .connected; .cancel() closes it for good."""
    from gi.repository import Gio

    st = {"conn": None, "out": None, "tid": 0}

    def retry():
        st["tid"] = 0
        connect()
        return False

    def dropped():
        was = st["conn"] is not None
        if was:
            try:
                st["conn"].close(None)
            except GLib.Error:
                pass
        st["conn"] = st["out"] = None
        h.connected = False
        if was and on_close:
            on_close()
        if h.alive and reconnect_ms and not st["tid"]:
            st["tid"] = GLib.timeout_add(reconnect_ms, retry)

    def got_line(line):
        try:
            obj = json.loads(line) if line.strip() else None
        except ValueError:
            obj = None
        if obj is not None:
            try:
                on_msg(obj)
            except Exception:  # noqa: BLE001 - a broken handler must not stop the stream
                traceback.print_exc()

    def done(client, res):
        try:
            conn = client.connect_finish(res)
        except GLib.Error:
            if h.alive and reconnect_ms and not st["tid"]:
                st["tid"] = GLib.timeout_add(reconnect_ms, retry)
            return
        if not h.alive:
            conn.close(None)
            return
        st["conn"], st["out"] = conn, conn.get_output_stream()
        h.connected = True
        if on_open:
            on_open()
        h.reader = _lines(
            conn.get_input_stream(),
            got_line,
            dropped,
            valid=lambda: conn is st["conn"],
            strip_cr=False,
        )

    def connect():
        if h.alive and st["conn"] is None:
            Gio.SocketClient.new().connect_async(
                Gio.UnixSocketAddress.new(str(path)), None, done
            )

    def send(obj):
        if st["out"] is None:
            return False
        try:
            st["out"].write_all((json.dumps(obj) + "\n").encode(), None)
            return True
        except GLib.Error:
            dropped()
            return False

    def cancel():
        if st["tid"]:
            GLib.source_remove(st["tid"])
        if st["conn"] is not None:
            try:
                st["conn"].close(None)
            except GLib.Error:
                pass
        st["conn"] = st["out"] = None

    h = _Handle(cancel)
    h.connected, h.send = False, send
    connect()
    return h
