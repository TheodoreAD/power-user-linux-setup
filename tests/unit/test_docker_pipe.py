"""The relay's own work, on every OS: which bytes reach the engine for the bytes a client sent."""

import ast
import asyncio
import json
import sys
from pathlib import Path

import pytest
from invoke import Context, Exit

from tasks import docker, docker_pipe, util


class _Sent:
    def __init__(self) -> None:
        self.data: bytes = b""

    def write(self, data: bytes) -> None:
        self.data += data

    async def drain(self) -> None:
        return


def _forwarded(sent: bytes) -> bytes:
    async def run() -> bytes:
        reader, writer = asyncio.StreamReader(limit=docker_pipe.LIMIT), _Sent()
        reader.feed_data(sent)
        reader.feed_eof()
        await docker_pipe.forward_requests(reader, writer)
        return writer.data

    return asyncio.run(run())


def _create(body: bytes, extra: bytes = b"") -> bytes:
    return b"POST /v1.57/containers/create?name=x HTTP/1.1\r\nHost: d\r\n" + extra + b"\r\n" + body


@pytest.mark.parametrize(
    ("windows", "wsl"),
    [
        (r"C:\Users\a b\code", "/mnt/c/Users/a b/code"),
        ("d:/data", "/mnt/d/data"),
        ("C:\\", "/mnt/c"),
        (r"\\wsl.localhost\Ubuntu-24.04\home\me", "/home/me"),
        (r"\\wsl$\Ubuntu", "/"),
        ("/var/run/docker.sock", "/var/run/docker.sock"),
        ("named-volume", "named-volume"),
    ],
)
def test_a_windows_path_becomes_the_one_wsl_uses(windows: str, wsl: str):
    assert docker_pipe.to_wsl(windows) == wsl


def test_a_new_container_gets_every_windows_folder_translated():
    host = {
        "Binds": [r"C:\code:/app:ro", "vol:/data", "/var/run/docker.sock:/var/run/docker.sock"],
        "Mounts": [
            {"Type": "bind", "Source": r"D:\x", "Target": "/x"},
            {"Type": "volume", "Source": "v", "Target": "/v"},
        ],
    }
    body = json.dumps({"Image": "i", "HostConfig": host}).encode()

    sent = _forwarded(_create(body, b"Content-Length: %d\r\n" % len(body)))

    head, _, new = sent.partition(b"\r\n\r\n")
    assert json.loads(new)["HostConfig"] == {
        "Binds": ["/mnt/c/code:/app:ro", "vol:/data", "/var/run/docker.sock:/var/run/docker.sock"],
        "Mounts": [
            {"Type": "bind", "Source": "/mnt/d/x", "Target": "/x"},
            {"Type": "volume", "Source": "v", "Target": "/v"},
        ],
    }
    assert b"Content-Length: %d" % len(new) in head
    assert head.count(b"Content-Length") == 1


def test_a_chunked_description_is_translated_too():
    body = json.dumps({"HostConfig": {"Binds": [r"C:\code:/app"]}}).encode()
    chunks = b"%x\r\n%s\r\n%x\r\n%s\r\n0\r\n\r\n" % (10, body[:10], len(body) - 10, body[10:])

    head, _, new = _forwarded(_create(chunks, b"Transfer-Encoding: chunked\r\n")).partition(b"\r\n\r\n")

    assert json.loads(new) == {"HostConfig": {"Binds": ["/mnt/c/code:/app"]}}
    assert b"chunked" not in head


def test_every_other_request_passes_unchanged_even_after_a_rewritten_one():
    body = b'{"HostConfig": {}}'
    ping = b"GET /_ping HTTP/1.1\r\nHost: d\r\n\r\n"
    load = b"POST /v1.57/images/load HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n3\r\n\x00\r\n\r\n0\r\n\r\n"

    sent = _forwarded(_create(body, b"Content-Length: %d\r\n" % len(body)) + ping + load + ping)

    assert sent.endswith(ping + load + ping)


def test_after_an_attach_the_bytes_are_a_plain_stream():
    attach = b"POST /v1.57/containers/x/attach?stdin=1 HTTP/1.1\r\nUpgrade: tcp\r\nConnection: Upgrade\r\n\r\n"
    typed = b"POST /containers/create HTTP/1.1\r\n\r\nnot a request, only typed text"

    assert _forwarded(attach + typed) == attach + typed


def test_a_description_that_is_not_json_is_left_for_the_engine_to_refuse():
    assert docker_pipe.rewrite_body(b"{broken") == b"{broken"
    assert docker_pipe.rewrite_body(b"[1]") == b"[1]"


@pytest.mark.parametrize(
    ("said", "wait"),
    [
        ("Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?", True),
        ("failed to connect to the docker API at unix:///var/run/docker.sock", True),
        ("There is no distribution with the supplied name.\nError code: Wsl/Service/WSL_E_DISTRO_NOT_FOUND", False),
        ("<3>WSL ERROR: CreateProcessCommon:725: execvpe(docker) failed: No such file or directory", False),
    ],
)
def test_only_an_engine_that_may_still_be_starting_is_waited_for(said: str, wait: bool):
    assert docker_pipe.worth_waiting(said) is wait


def test_what_windows_starts_at_sign_in_needs_no_project_environment():
    interpreter, script, *options = docker.pipe_command("Ubuntu")

    assert interpreter.endswith("pythonw.exe")
    assert sys.prefix == sys.base_prefix or sys.prefix not in interpreter
    assert script == docker_pipe.__file__
    assert options[-2:] == ["--distro", "Ubuntu"]


def test_connecting_is_refused_where_there_is_no_windows(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.LINUX)
    with pytest.raises(Exit, match="native Windows"):
        docker.connect_windows.body(Context())


def test_the_relay_imports_only_the_standard_library():
    imported: set[str] = set()
    for node in ast.walk(ast.parse(Path(docker_pipe.__file__).read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "a relative import")
    assert {name.partition(".")[0] for name in imported} <= sys.stdlib_module_names


def test_an_engine_that_does_not_answer_is_reported_the_way_docker_reports_errors():
    head, _, body = docker_pipe.error_response("why").partition(b"\r\n\r\n")

    assert head.startswith(b"HTTP/1.1 503 ")
    assert json.loads(body) == {"message": "why"}
