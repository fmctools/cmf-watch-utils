import asyncio
import re
import struct
import sys

from .profile import PROFILE, WP3_PROFILE, get_profile

SERVICE = "e49a3001-f69a-11e8-8eb2-f2801f1b9fd1"
WRITE = "e49a3002-f69a-11e8-8eb2-f2801f1b9fd1"
NOTIFY = "e49a3003-f69a-11e8-8eb2-f2801f1b9fd1"
ACK = struct.pack("<BHI", 0x7f, 4, 100000)


def packet(kind, value):
    body = struct.pack("<BH", kind, len(value)) + value
    return struct.pack("<BBBH", 0x1d, 0x10, 0x81, len(body)) + body


class DebugStreamError(ValueError):
    pass


class LogFrames:
    def __init__(self):
        self.buffer = bytearray()
        self.queue = asyncio.Queue()
        self.error = None
        self.offset = 0
        self.previous = None

    def notify(self, sender, data):
        if self.error is not None:
            return
        self.buffer.extend(data)
        try:
            while len(self.buffer) >= 5:
                service, command, kind, size = struct.unpack_from("<BBBH", self.buffer)
                if service != 0x1d or kind != 0x81 or size > 4096:
                    reason = "service" if service != 0x1d else "parameter type" if kind != 0x81 else "length"
                    previous = "none" if self.previous is None else f"command {self.previous[0]:#04x}, length {self.previous[1]}"
                    raise DebugStreamError(f"Invalid debug-shell frame: unexpected {reason}; stream offset {self.offset}; "
                                     f"notification length {len(data)}; previous frame {previous}. Reconnect and resume")
                if len(self.buffer) < 5 + size:
                    break
                body = bytes(self.buffer[5:5 + size])
                del self.buffer[:5 + size]
                self.offset += 5 + size
                self.previous = (command, size)
                if self.queue.qsize() >= 2048:
                    raise DebugStreamError("Debug-shell receive queue overflow")
                self.queue.put_nowait((command, body))
        except ValueError as error:
            self.error = error
            self.buffer.clear()
            while not self.queue.empty():
                self.queue.get_nowait()
            self.queue.put_nowait(error)


def log_text(body):
    output = bytearray()
    while body:
        if len(body) < 3:
            raise ValueError("Truncated debug-shell TLV")
        _, size = struct.unpack_from("<BH", body)
        if size > len(body) - 3:
            raise ValueError("Truncated debug-shell text")
        output.extend(body[3:3 + size])
        body = body[3 + size:]
    return output.decode("ascii", errors="replace").replace("\0", "")


def memory_rows(text):
    values = {}
    for line in text.splitlines():
        match = re.match(r"^([0-9a-fA-F]{8}):\s*((?:[0-9a-fA-F]{8}\s+){0,3}[0-9a-fA-F]{8})(?:\s|$)", line)
        if match:
            address = int(match[1], 16)
            for index, word in enumerate(match[2].split()):
                for offset, byte in enumerate(struct.pack("<I", int(word, 16))):
                    key = address + index * 4 + offset
                    if key in values and values[key] != byte:
                        raise ValueError("Memory changed within one debug-shell response")
                    values[key] = byte
    return values


class Shell:
    def __init__(self, client, timeout=12, allow_log_control=False, profile=PROFILE):
        self.profile = get_profile(profile)
        self.client = client
        self.frames = LogFrames()
        self.timeout = timeout
        self.allow_log_control = allow_log_control
        self.memory_retries = 0
        self.progress = None

    async def send(self, data):
        if len(data) > 244:
            raise ValueError("Oversized debug-shell packet")
        await asyncio.wait_for(self.client.write_gatt_char(WRITE, data, response=True), self.timeout)

    async def collect(self, expect=None):
        deadline = asyncio.get_running_loop().time() + self.timeout
        text = ""
        ack = False
        while True:
            left = deadline - asyncio.get_running_loop().time()
            if left <= 0:
                raise TimeoutError("Incomplete debug-shell response; reconnect and resume")
            try:
                item = await asyncio.wait_for(self.frames.queue.get(), min(left, .3) if ack and expect is None else left)
            except asyncio.TimeoutError:
                if ack and expect is None:
                    return text
                raise TimeoutError("Incomplete debug-shell response; reconnect and resume") from None
            if isinstance(item, Exception):
                raise item
            command, body = item
            if command == 0x10:
                if body != ACK:
                    raise ValueError("Unexpected debug-shell acknowledgement")
                ack = True
            elif command == 0xf0:
                text += log_text(body)
            elif command != 0xf1:
                raise ValueError("Unexpected debug-shell response")
            if len(text) > 512 * 1024:
                raise ValueError("Oversized debug-shell response")
            messages = "\n".join(line for line in text.lower().splitlines()
                                 if not re.match(r"^[0-9a-f]{8}:\s+[0-9a-f]{8}(?:\s|$)", line))
            for error in ("nand read error", "nand write error", "flash read fail",
                          "exceed storage capacity", "malloc fail", "command not found"):
                if error in messages:
                    raise ValueError(f"Watch reported a debug-shell read failure ({error})")
            if ack and expect is not None and expect(text):
                return text

    def drain(self):
        if self.frames.error is not None:
            raise self.frames.error
        while not self.frames.queue.empty():
            self.frames.queue.get_nowait()

    async def open(self):
        await self.client.start_notify(NOTIFY, self.frames.notify)
        for code in (1, 0x21 if self.profile.name == WP3_PROFILE else 0x20):
            self.drain()
            await self.send(packet(0, struct.pack("<H", code)))
            await self.collect()

    async def request(self, commands, expect):
        if isinstance(commands, str):
            commands = [commands]
        if not 1 <= len(commands) <= 8:
            raise ValueError("Invalid debug-shell command count")
        if self.profile.name == WP3_PROFILE and len(commands) != 1:
            raise ValueError("WP3 storage requests require one command per transaction")
        for command in commands:
            if re.fullmatch(r"dbg mdw [0-9a-f]+ [0-9a-f]+", command):
                _, _, address, count = command.split()
                self.check_memory(int(address, 16), int(count, 16) * 4)
                if self.profile.name == WP3_PROFILE and int(count, 16) > 16:
                    raise ValueError("Use memory() for WP3 reads larger than 64 bytes")
            elif re.fullmatch(r"dbg fread spinand_flash 0x[0-9a-f]+", command):
                offset = int(command.rsplit(" ", 1)[1], 16)
                if not self.allow_log_control or offset % 2048 or not 0 <= offset < self.profile.nand_bytes:
                    raise ValueError("NAND adapter reads require log-writeback consent and valid bounds")
            elif command not in ("actlog rt_log enable", "actlog rt_log disable") or not self.allow_log_control:
                raise ValueError("Command is outside the storage reader allowlist")
        if self.profile.name == WP3_PROFILE:
            commands = [*commands, "dbg mdw 10000000 20"]
        body = b"".join(struct.pack("<BH", 1, len(command)) + command.encode("ascii") for command in commands)
        wire = struct.pack("<BBBH", 0x1d, 0x10, 0x81, len(body)) + body
        if len(wire) > 244:
            raise ValueError("Oversized debug-shell batch")
        try:
            self.drain()
            await self.send(wire)
            return await self.collect(expect)
        except (TimeoutError, ValueError) as error:
            raise type(error)(str(error) + "; request: " + "; ".join(commands)) from None

    @staticmethod
    def check_memory(address, size):
        ranges = ((0x10000000, 0x10400000), (0x11800000, 0x11801000),
                  (0x12000000, 0x12400000), (0x38000000, 0x38800000),
                  (0x40010300, 0x40010340))
        if (not 0 < size <= 512 or size % 4 or address % 4 or
                not any(start <= address and address + size <= end for start, end in ranges)):
            raise ValueError("Memory request outside the verified storage read ranges")

    async def memory(self, address, size):
        self.check_memory(address, size)
        if self.profile.name == WP3_PROFILE and size > 64:
            return b"".join([await self.memory(address + offset, min(64, size - offset))
                             for offset in range(0, size, 64)])
        def ready(text):
            values = memory_rows(text)
            return all(address + offset in values for offset in range(size))
        for attempt in range(3):
            try:
                text = await self.request(f"dbg mdw {address:x} {size // 4:x}", ready)
                values = memory_rows(text)
                return bytes(values[address + offset] for offset in range(size))
            except TimeoutError:
                if attempt == 2 or self.frames.buffer:
                    raise
                self.memory_retries += 1
                message = f"Incomplete memory response at {address:#x}; repeating the full read ({attempt + 2}/3)"
                if self.progress:
                    self.progress.warning(message)
                else:
                    print(message, file=sys.stderr)
