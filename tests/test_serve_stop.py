"""Ctrl-C on pagevet-serve: running calls finish, an idle connection doesn't hold it up, and Python exits cleanly."""

import contextlib
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="sends SIGINT")
BODY = json.dumps({"html": "<p>hello</p>"}).encode()
HEAD = b"POST /guard HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n\r\n" % len(BODY)


def _start(stderr=subprocess.PIPE):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    # A shell's background jobs ignore Ctrl-C and pass that on, so the child sets Python's normal handler itself.
    code = "import signal, sys; signal.signal(signal.SIGINT, signal.default_int_handler); from pagevet.serve import main; sys.exit(main())"
    proc = subprocess.Popen([sys.executable, "-c", code, "--port", str(port)], stderr=stderr)  # noqa: S603
    proc.limit = threading.Timer(20, proc.kill)  # a broken server fails the test, never hangs it
    proc.limit.start()
    if proc.stderr:
        assert b"http://" in proc.stderr.readline()
    return proc, port


def _end(proc):
    proc.limit.cancel()
    proc.kill()
    proc.wait()
    if proc.stderr:
        proc.stderr.close()


@pytest.fixture
def served():
    proc, port = _start()
    yield proc, port
    _end(proc)


def _connect(port, data=b""):
    c = socket.create_connection(("127.0.0.1", port), 10)
    c.sendall(data)
    return c


def _read(c):
    out = b""
    while chunk := c.recv(65536):
        out += chunk
    return out


def test_a_call_being_answered_finishes_after_ctrl_c(served):
    proc, port = served
    call = _connect(port, HEAD)  # the body is still on its way
    time.sleep(1)
    proc.send_signal(signal.SIGINT)
    assert b"finishing 1 call" in proc.stderr.readline()
    call.sendall(BODY)
    assert b" 200 " in _read(call).split(b"\r\n")[0]
    assert proc.wait(4) == 0


def test_a_second_ctrl_c_stops_at_once(served):
    proc, port = served
    _call = _connect(port, HEAD)
    time.sleep(1)
    proc.send_signal(signal.SIGINT)
    assert b"finishing" in proc.stderr.readline()
    proc.send_signal(signal.SIGINT)
    assert proc.wait(3) == 0


def test_an_idle_connection_does_not_hold_up_ctrl_c(served):
    proc, port = served
    _idle = _connect(port)
    time.sleep(0.3)
    proc.send_signal(signal.SIGINT)
    assert proc.wait(3) == 0


def test_a_call_that_outlasts_the_wait_can_no_longer_write_to_stderr(capsys):
    from pagevet import serve
    server = serve.Server(("127.0.0.1", 0), serve.make_handler(lambda u: ""))
    with server.answering():
        server.stop(wait=0.05)
        late = threading.Thread(target=server.log, args=("late",), daemon=True)
        late.start()
        late.join(0.2)
        assert late.is_alive()
    assert "late" not in capsys.readouterr().err


@pytest.mark.parametrize("gap", [0, 0.001, 0.004, 0.02])
def test_ctrl_c_at_any_moment_and_any_number_of_times_exits_cleanly(gap):
    proc, _port = _start()  # the first press comes right after the banner, the rest until Python is gone
    try:
        while proc.poll() is None:
            proc.send_signal(signal.SIGINT)
            time.sleep(gap)
        assert (proc.returncode, proc.stderr.read()) == (0, b"")
    finally:
        _end(proc)


def test_a_call_still_gets_its_answer_when_nobody_reads_stderr_any_more(served):
    proc, port = served
    call = _connect(port, HEAD)
    time.sleep(1)
    proc.stderr.close()  # as when Ctrl-C also stops the "tee" in "pagevet-serve 2>&1 | tee log"
    proc.send_signal(signal.SIGINT)
    time.sleep(0.3)
    call.sendall(BODY)
    assert b" 200 " in _read(call).split(b"\r\n")[0]
    assert proc.wait(4) == 0


def test_a_full_stderr_pipe_does_not_hold_up_ctrl_c():
    reader, writer = os.pipe()
    proc, port = _start(writer)
    try:
        assert b"http://" in os.read(reader, 1000)
        os.set_blocking(writer, False)
        for size in (4096, 1):
            with contextlib.suppress(BlockingIOError):
                while True:
                    os.write(writer, b"x" * size)
        os.set_blocking(writer, True)  # the child shares this setting
        os.read(reader, 20)  # room for part of a line only
        _call = _connect(port, HEAD)
        time.sleep(1)
        proc.send_signal(signal.SIGINT)
        time.sleep(0.3)
        proc.send_signal(signal.SIGINT)
        assert proc.wait(5) == 0
    finally:
        _end(proc)
        os.close(reader)
        os.close(writer)


def _in_process(server_class):
    from pagevet import serve
    return server_class(("127.0.0.1", 0), serve.make_handler(lambda u: ""))


def test_calls_still_waiting_to_be_accepted_are_answered():
    from pagevet.serve import Server
    server = _in_process(Server)  # never accepts by itself: the calls sit in the system's queue, as on a busy server
    calls = [_connect(server.server_port, HEAD + BODY) for _ in range(3)]
    assert server.stop()
    assert [_read(c).split(b"\r\n")[0].split()[1:2] for c in calls] == [[b"200"]] * 3


def test_an_accepted_call_whose_thread_has_not_read_it_yet_is_answered():
    from pagevet.serve import Server
    accepted = threading.Event()

    class Slow(Server):
        def process_request_thread(self, request, client_address):
            accepted.set()
            time.sleep(0.5)  # a busy server gets to it late
            super().process_request_thread(request, client_address)

    server = _in_process(Slow)
    threading.Thread(target=server.run, daemon=True).start()
    call = _connect(server.server_port, HEAD + BODY)
    assert accepted.wait(5)
    server.press()
    assert server.stop()
    assert b" 200 " in _read(call).split(b"\r\n")[0]


def test_an_idle_connection_in_the_queue_does_not_hold_up_stopping():
    from pagevet.serve import Server
    server = _in_process(Server)
    _idle = _connect(server.server_port)
    start = time.monotonic()
    assert server.stop()
    assert time.monotonic() - start < 2


def test_accepting_queued_calls_counts_towards_the_wait():
    from pagevet.serve import Server

    class Slow(Server):
        def process_request(self, request, client_address):
            time.sleep(0.2)  # on a loaded server each one takes this long
            super().process_request(request, client_address)

    server = _in_process(Slow)
    _calls = [_connect(server.server_port, HEAD) for _ in range(30)]
    start = time.monotonic()
    server.stop(wait=0.5)
    assert time.monotonic() - start < 3  # all 30 would take 6 seconds


def test_looking_for_waiting_calls_needs_no_free_file_descriptor():
    import resource

    from pagevet.serve import Server
    server = _in_process(Server)
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    taken = []
    try:
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, hard))
        with contextlib.suppress(OSError):
            while True:
                taken.append(os.dup(server.fileno()))
        assert server._arrived() == 0
    finally:
        for fd in taken:
            os.close(fd)
        resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard))
        server.stop()


def test_stopping_twice_is_harmless():
    from pagevet.serve import Server
    server = _in_process(Server)
    assert server.stop()
    server.stop()


def test_only_calls_that_begin_after_ctrl_c_wait_and_they_go_one_at_a_time_in_order():
    from pagevet.serve import Server
    server, order, inside = _in_process(Server), [], []

    def scan(name, turn, go):
        with turn:
            order.append(name)
            inside.append(name)
            go.wait(10)
            inside.remove(name)

    def start(name, go, turn=None):
        t = threading.Thread(target=scan, args=(name, turn or server.turn(), go), daemon=True)
        t.start()
        time.sleep(0.05)
        return t

    running, fetching, late = threading.Event(), server.turn(), threading.Event()
    late.set()
    threads = [start(f"running {i}", running) for i in range(8)]
    assert len(inside) == 8  # no limit before Ctrl-C
    server.stop()
    threads += [start(f"late {i}", late) for i in range(5)]
    threads.append(start("was fetching at Ctrl-C", running, fetching))  # began before it, so it doesn't wait
    assert len(inside) == 9
    assert "late 0" not in order
    running.set()
    for t in threads:
        t.join(10)
    assert order[9:] == [f"late {i}" for i in range(5)]


def test_the_wait_starts_after_the_steps_before_it():
    from pagevet.serve import Server

    class Slow(Server):
        def _tell(self):
            time.sleep(1)  # on a loaded server it can take this long
            return super()._tell()

    server, scanning = _in_process(Slow), threading.Event()

    def call():
        with server.answering(), server.turn():
            scanning.set()
            time.sleep(1.5)

    threading.Thread(target=call, daemon=True).start()
    assert scanning.wait(5)
    server.stop(wait=1)
    assert server._calls == 0  # it was done when ``stop`` returned, not cut off


def test_a_call_that_is_fetching_its_page_at_ctrl_c_is_answered():
    from pagevet import serve
    fetching, go = threading.Event(), threading.Event()

    def fetch(url):
        fetching.set()
        assert go.wait(5)
        return "<p>hello</p>"

    server = serve.Server(("127.0.0.1", 0), serve.make_handler(fetch))
    threading.Thread(target=server.run, daemon=True).start()
    body = json.dumps({"url": "http://example.com/"}).encode()
    call = _connect(server.server_port, b"POST /guard HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
    assert fetching.wait(5)
    server.press()
    threading.Timer(0.5, go.set).start()
    assert server.stop()
    assert b" 200 " in _read(call).split(b"\r\n")[0]


def test_a_scan_that_fails_lets_the_next_call_run():
    from pagevet.serve import Server
    server, done = _in_process(Server), threading.Event()
    server.stop()
    with contextlib.suppress(ValueError), server.turn():
        raise ValueError

    def late():
        with server.turn():
            done.set()

    threading.Thread(target=late, daemon=True).start()
    assert done.wait(3)


def test_a_second_ctrl_c_while_a_page_is_being_scanned_stops_at_once():
    from pagevet.serve import Server
    server, scanning, go = _in_process(Server), threading.Event(), threading.Event()

    def call():
        with server.answering(), server.turn():
            scanning.set()
            go.wait(10)

    threading.Thread(target=call, daemon=True).start()
    assert scanning.wait(5)
    server.press()
    threading.Timer(0.5, server.press).start()
    start = time.monotonic()
    server.stop(wait=8)
    took = time.monotonic() - start
    go.set()
    assert 0.4 < took < 4


def _no_threads(monkeypatch, *allowed, error=RuntimeError):
    real = threading.Thread.start

    def start(self):
        if self not in allowed:
            raise error("can't start new thread")
        real(self)

    monkeypatch.setattr(threading.Thread, "start", start)


@pytest.mark.parametrize("error", [RuntimeError, MemoryError])
def test_no_thread_for_a_call_and_a_full_stderr_do_not_hang_the_server(monkeypatch, error):
    from pagevet import serve
    server = serve.Server(("127.0.0.1", 0), serve.make_handler(lambda u: ""))
    reader, writer = os.pipe()
    os.set_blocking(writer, False)
    with contextlib.suppress(BlockingIOError):
        while True:
            os.write(writer, b"x")
    os.set_blocking(writer, True)

    def serve_and_stop():
        server.run()
        server.stop(wait=0.2)

    running = threading.Thread(target=serve_and_stop, daemon=True)
    with open(writer, "w", buffering=1) as full, monkeypatch.context() as m, server.answering():  # and one call is running
        m.setattr(sys, "stderr", full)
        _no_threads(m, running, server._loop, error=error)
        running.start()
        call = _connect(server.server_port, HEAD + BODY)
        call.settimeout(3)
        with contextlib.suppress(OSError):
            _read(call)
        server.press()
        running.join(5)
        stuck = running.is_alive()
        os.close(reader)  # frees a stuck write, so that the test ends either way
    assert not stuck


@pytest.mark.parametrize(("message", "logged"), [(("can't start new thread",), "can't start new thread"), ((), "MemoryError")])
def test_a_call_without_a_thread_is_logged_when_there_is_room(monkeypatch, capfd, message, logged):
    from pagevet import serve
    server = serve.Server(("127.0.0.1", 0), serve.make_handler(lambda u: ""))
    _call = _connect(server.server_port, HEAD + BODY)
    with monkeypatch.context() as m:
        _no_threads(m, error=lambda _: MemoryError(*message))
        server.handle_request()
    server.stop()
    assert f"closed without an answer: {logged}\n" in capfd.readouterr().err
