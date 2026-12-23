"""The Docker engine in WSL, on the named pipe where Windows programs look for Docker.

docker.exe, kind, Tilt, compose and the rest open `\\\\.\\pipe\\docker_engine` unless told otherwise. This
listens there and carries each connection to the engine through `wsl.exe` and docker's own
`docker system dial-stdio`. So no network port is open, the engine's configuration stays as it is,
nothing needs admin, and nobody sets DOCKER_HOST.

Three things it does beyond carrying bytes:

- **Folders.** `-v C:\\code:/app` names a folder the engine cannot see under that name. Requests that
  create containers or volumes get such paths rewritten to `/mnt/c/code`.
- **Sleep.** WSL is not started before the first use. After it, one waiting connection keeps WSL from
  stopping on its own, as it does seconds after its last program ends. When nothing was asked for a
  while and no container runs, that connection is dropped and WSL may stop.
- **Errors.** If the engine does not answer, the reply is a Docker error saying so, not a broken pipe.

Standard library only: `inv docker.connect-windows` has Windows start this file at sign-in, with no
project environment around it.
"""

# pyrefly: ignore-errors[missing-attribute]
# Structural, as in windows.py: pyrefly checks for Linux, where asyncio serves no named pipes.

import argparse
import asyncio
import contextlib
import json
import logging
import re
import subprocess
import sys
import time
from collections.abc import Coroutine
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Protocol, cast

PIPE = r"\\.\pipe\docker_engine"
STOP_SUFFIX = "_pulse_stop"
LIMIT = 1 << 20
SPARES = 2
START_TIMEOUT_S = 60
SAME_ANSWER_S = 5
IDLE_S = 600

log = logging.getLogger("docker_pipe")

_DRIVE = re.compile(r"^([A-Za-z]):[\\/]*(.*)$", re.DOTALL)
_WSL_SHARE = re.compile(r"^[\\/]{2}wsl(?:\.localhost|\$)[\\/][^\\/]+(.*)$", re.IGNORECASE | re.DOTALL)
# `C:\code:/app:ro`, where the first colon belongs to the drive.
_BIND = re.compile(r"^([A-Za-z]:[\\/][^:]*|[\\/]{2}wsl[^:]*):(.*)$", re.IGNORECASE | re.DOTALL)
_REWRITTEN = re.compile(rb"^POST (?:/v[\d.]+)?/(containers|volumes)/create(?:\?\S*)? ")
# These requests turn the connection into a plain two-way stream.
_HIJACKED = re.compile(rb"^POST (?:/v[\d.]+)?/(containers/[^/]+/attach|exec/[^/]+/start|session|grpc)[? ]")


class Writer(Protocol):
    """The part of asyncio.StreamWriter used here."""

    def write(self, data: bytes) -> None: ...
    async def drain(self) -> None: ...


def to_wsl(path: str) -> str:
    """A Windows path as the WSL distro sees it. Anything else comes back unchanged."""
    if drive := _DRIVE.match(path):
        rest = drive.group(2).replace("\\", "/")
        return f"/mnt/{drive.group(1).lower()}/{rest}".rstrip("/")
    if share := _WSL_SHARE.match(path):
        return share.group(1).replace("\\", "/") or "/"
    return path


def _translate_bind(bind: str) -> str:
    found = _BIND.match(bind)
    return f"{to_wsl(found.group(1))}:{found.group(2)}" if found else bind


def rewrite_body(body: bytes) -> bytes:
    """A container's or volume's description with its Windows paths translated. What it cannot read
    it leaves alone: the engine is the one to complain about it."""
    try:
        parsed = cast(object, json.loads(body))
    except ValueError:
        return body
    if not isinstance(parsed, dict):
        return body
    spec = cast(dict[str, object], parsed)
    host = spec.get("HostConfig")
    if isinstance(host, dict):
        host_config = cast(dict[str, object], host)
        if isinstance(binds := host_config.get("Binds"), list):
            host_config["Binds"] = [_translate_bind(str(bind)) for bind in cast(list[object], binds)]
        if isinstance(mounts := host_config.get("Mounts"), list):
            for mount in cast(list[dict[str, object]], mounts):
                if mount.get("Type") == "bind":
                    mount["Source"] = to_wsl(str(mount.get("Source", "")))
    if isinstance(options := spec.get("DriverOpts"), dict):
        driver = cast(dict[str, object], options)
        if "device" in driver:
            driver["device"] = to_wsl(str(driver["device"]))
    return json.dumps(spec).encode()


def _header(head: bytes, name: bytes) -> bytes | None:
    found = re.search(rb"\r\n" + re.escape(name) + rb":[ \t]*([^\r\n]*)", head, re.IGNORECASE)
    return found.group(1).strip() if found else None


async def _copy_exactly(reader: asyncio.StreamReader, writer: Writer, count: int) -> None:
    while count:
        data = await reader.read(min(count, 65536))
        if not data:
            raise asyncio.IncompleteReadError(b"", count)
        writer.write(data)
        await writer.drain()
        count -= len(data)


class _Buffer:
    """A Writer that keeps what it is given."""

    def __init__(self) -> None:
        self.data: bytearray = bytearray()

    def write(self, data: bytes) -> None:
        self.data += data

    async def drain(self) -> None:
        return


async def _copy_chunked(reader: asyncio.StreamReader, writer: Writer, *, framed: bool) -> None:
    """A chunked body: as it is, or only its content when not `framed`."""
    while True:
        line = await reader.readuntil(b"\r\n")
        size = int(line.split(b";")[0], 16)
        if framed:
            writer.write(line)
        if size == 0:
            break
        await _copy_exactly(reader, writer, size)
        end = await reader.readexactly(2)
        if framed:
            writer.write(end)
    while True:  # trailers, up to an empty line
        line = await reader.readuntil(b"\r\n")
        if framed:
            writer.write(line)
        if line == b"\r\n":
            break
    await writer.drain()


async def _copy_all(reader: asyncio.StreamReader, writer: Writer) -> None:
    while data := await reader.read(65536):
        writer.write(data)
        await writer.drain()


async def forward_requests(reader: asyncio.StreamReader, writer: Writer) -> None:
    """Carry a client's requests to the engine, until the client stops sending."""
    while True:
        try:
            head = await reader.readuntil(b"\r\n\r\n")
        except asyncio.IncompleteReadError as end:
            if end.partial:
                writer.write(end.partial)
                await writer.drain()
            return
        chunked = (_header(head, b"Transfer-Encoding") or b"").lower() == b"chunked"
        length = int(_header(head, b"Content-Length") or 0)
        if _header(head, b"Upgrade") is not None or _HIJACKED.match(head):
            writer.write(head)
            await writer.drain()
            await _copy_all(reader, writer)
            return
        if _REWRITTEN.match(head):
            body = _Buffer()
            if chunked:
                await _copy_chunked(reader, body, framed=False)
            else:
                await _copy_exactly(reader, body, length)
            new = rewrite_body(bytes(body.data))
            kept = re.sub(rb"\r\n(?:Content-Length|Transfer-Encoding):[^\r\n]*", b"", head, flags=re.IGNORECASE)
            writer.write(kept[:-2] + b"Content-Length: %d\r\n\r\n" % len(new) + new)
            await writer.drain()
            continue
        writer.write(head)
        if chunked:
            await _copy_chunked(reader, writer, framed=True)
        else:
            await _copy_exactly(reader, writer, length)
            await writer.drain()


def error_response(message: str) -> bytes:
    """An answer every Docker client shows as `Error response from daemon: <message>`."""
    body = json.dumps({"message": message}).encode()
    head = "HTTP/1.1 503 Service Unavailable\r\nContent-Type: application/json\r\nConnection: close\r\n"
    return f"{head}Content-Length: {len(body)}\r\n\r\n".encode() + body


def worth_waiting(said: str) -> bool:
    """Whether docker's own words mean an engine that may still be starting. No such distro, or no
    docker in it, will not get better by waiting."""
    return "docker daemon" in said.lower() or "docker api" in said.lower()


def first_line(said: str) -> str:
    return next((line.strip() for line in said.splitlines() if line.strip()), "no answer")


class Engine:
    """Connections to the engine in one WSL distro, a few of them opened ahead of need: starting
    `wsl.exe` takes about a tenth of a second, which every docker command would otherwise pay."""

    def __init__(self, distro: str | None) -> None:
        self._wsl: list[str] = ["wsl.exe", *(["-d", distro] if distro else []), "-e"]
        self._spares: list[asyncio.subprocess.Process] = []
        self._answering: bool = False
        self._wrong: tuple[float, str] | None = None
        self._waking: asyncio.Lock = asyncio.Lock()
        self._tasks: set[asyncio.Task[None]] = set()
        self.open: int = 0
        self.last_used: float = time.monotonic()

    def _background(self, work: Coroutine[object, object, None]) -> None:
        task = asyncio.ensure_future(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _docker(self, *args: str) -> tuple[bool, str]:
        process = await asyncio.create_subprocess_exec(
            *self._wsl,
            "docker",
            *args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=_NO_WINDOW,
        )
        try:
            out, _ = await asyncio.wait_for(process.communicate(), START_TIMEOUT_S)
        except TimeoutError:
            process.kill()
            return False, "no answer"
        return process.returncode == 0, out.replace(b"\0", b"").decode(errors="replace").strip()

    async def _wake(self) -> str | None:
        """Wait until the engine answers, starting WSL if it is stopped. What is wrong, if it does not."""
        async with self._waking:
            # One docker command connects several times: the later ones get the same answer at once.
            if self._wrong is not None and time.monotonic() - self._wrong[0] < SAME_ANSWER_S:
                return self._wrong[1]
            self._wrong = None
            deadline = time.monotonic() + START_TIMEOUT_S
            while not self._answering:
                self._answering, said = await self._docker("version", "--format", "{{.Server.Version}}")
                if not self._answering:
                    if not worth_waiting(said) or time.monotonic() > deadline:
                        self._wrong = (time.monotonic(), first_line(said))
                        return self._wrong[1]
                    await asyncio.sleep(1)
            return None

    async def _dial(self) -> asyncio.subprocess.Process:
        return await asyncio.create_subprocess_exec(
            *self._wsl,
            "docker",
            "system",
            "dial-stdio",
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            limit=LIMIT,
            creationflags=_NO_WINDOW,
        )

    async def _refill(self) -> None:
        while len(self._spares) < SPARES:
            self._spares.append(await self._dial())

    async def connect(self) -> asyncio.subprocess.Process | str:
        """A fresh connection, or what is wrong."""
        while self._spares:
            process = self._spares.pop(0)
            if process.returncode is None:
                self._background(self._refill())
                return process
            self._answering = False  # WSL or the engine stopped under it
        if (wrong := await self._wake()) is not None:
            return wrong
        process = await self._dial()
        self._background(self._refill())
        return process

    async def rest_when_idle(self) -> None:
        """Drop the spare connections once nothing needs WSL awake."""
        while True:
            await asyncio.sleep(60)
            if self.open or not self._spares or time.monotonic() - self.last_used < IDLE_S:
                continue
            ok, running = await self._docker("ps", "--quiet")
            if ok and not running and not self.open:
                spares = self._spares.copy()
                self._spares.clear()
                self._answering = False
                for process in spares:
                    with contextlib.suppress(ProcessLookupError):
                        process.kill()
                log.info("idle: WSL may stop now")


async def handle(engine: Engine, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """One client's connection, from its first request to its last answer."""
    engine.open += 1
    process: asyncio.subprocess.Process | None = None
    upward: asyncio.Task[None] | None = None
    try:
        connected = await engine.connect()
        if isinstance(connected, str):
            log.warning("the engine does not answer: %s", connected)
            _ = await reader.readuntil(b"\r\n\r\n")
            writer.write(error_response(f"the Docker engine in WSL does not answer ({connected})"))
            await writer.drain()
            return
        process = connected
        assert process.stdin is not None
        assert process.stdout is not None
        upward = asyncio.ensure_future(_send(reader, process.stdin))
        await _copy_all(process.stdout, writer)
    except (OSError, asyncio.IncompleteReadError) as error:
        log.debug("connection ended: %s", error)
    finally:
        if upward is not None:
            _ = upward.cancel()
        with contextlib.suppress(OSError):
            writer.close()
        if process is not None:
            await _finish(process)
        engine.open -= 1
        engine.last_used = time.monotonic()


async def _send(reader: asyncio.StreamReader, stdin: asyncio.StreamWriter) -> None:
    with contextlib.suppress(OSError, asyncio.IncompleteReadError):
        await forward_requests(reader, stdin)
    # The client may be done sending and still wait for the answer: `docker run -i` does that.
    with contextlib.suppress(OSError):
        stdin.close()


async def _finish(process: asyncio.subprocess.Process) -> None:
    if process.stdin is not None:
        with contextlib.suppress(OSError):
            process.stdin.close()
    try:
        _ = await asyncio.wait_for(process.wait(), 2)
    except TimeoutError:
        with contextlib.suppress(ProcessLookupError):
            process.kill()


async def serve(pipe: str, distro: str | None) -> None:
    """Listen on `pipe` for good. Raises PermissionError if another program already does."""
    engine = Engine(distro)
    handlers: set[asyncio.Task[None]] = set()

    def accept(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.ensure_future(handle(engine, reader, writer))
        handlers.add(task)
        task.add_done_callback(handlers.discard)

    def protocol() -> asyncio.StreamReaderProtocol:
        return asyncio.StreamReaderProtocol(asyncio.StreamReader(limit=LIMIT), accept)

    if sys.platform != "win32":
        raise RuntimeError("named pipes are for native Windows")
    loop = cast(asyncio.ProactorEventLoop, asyncio.get_running_loop())
    _ = await loop.start_serving_pipe(protocol, pipe)
    # Opening this second pipe ends the program. Its presence also says the first one is ours.
    stopping = asyncio.Event()

    def stop() -> asyncio.StreamReaderProtocol:
        stopping.set()
        return asyncio.StreamReaderProtocol(asyncio.StreamReader())

    _ = await loop.start_serving_pipe(stop, pipe + STOP_SUFFIX)
    log.info("listening on %s for %s", pipe, distro or "the default distro")
    resting = asyncio.ensure_future(engine.rest_when_idle())
    _ = await stopping.wait()
    _ = resting.cancel()
    log.info("stopped")


# subprocess.CREATE_NO_WINDOW and DETACHED_PROCESS, which only exist on Windows.
_NO_WINDOW = 0x08000000
DETACHED = 0x00000008


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve the Docker engine in WSL on a Windows named pipe.")
    _ = parser.add_argument("--distro", help="the WSL distro to use (default: WSL's own default)")
    _ = parser.add_argument("--pipe", default=PIPE)
    _ = parser.add_argument("--log", type=Path, help="write to this file instead of the terminal")
    args = parser.parse_args()
    log_file = cast(Path | None, args.log)
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handler: logging.Handler = RotatingFileHandler(log_file, maxBytes=200_000, backupCount=1, encoding="utf-8")
    else:
        handler = logging.StreamHandler()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=[handler])
    logging.getLogger("asyncio").setLevel(logging.CRITICAL)
    try:
        asyncio.run(serve(cast(str, args.pipe), cast(str | None, args.distro)))
    except PermissionError:
        log.critical("another program already serves %s: Docker Desktop, or a second copy", cast(str, args.pipe))
        return 1
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
