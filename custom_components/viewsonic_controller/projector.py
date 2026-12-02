"""Async client for the ViewSonic projector "RS-232/LAN Control Protocol" V1.5 (TCP 4661).

Packet format (binary):
    <type> 0x14 0x00 <length lo> <length hi> <payload> <checksum>
    - checksum: low byte of the sum of all bytes except the first one
    - write: type 0x06, payload ``0x34 <command:2> <value>``
    - read:  type 0x07, payload ``0x34 0x00 0x00 <command:2>``

Replies use the same framing: type 0x03 is an ack, 0x00 means the command is not
available (e.g. while the projector is in standby) and 0x05 is a read reply whose
payload is ``0x00 0x00 <value, little endian>``.

This module has no Home Assistant dependencies.
"""

import asyncio
import logging

_LOGGER = logging.getLogger(__name__)

PORT = 4661

# Write commands (see docs/RS-232 LAN Control Protocol Specification V1.5.pdf)
WRITE_POWER_ON = b"\x11\x00"
WRITE_POWER_OFF = b"\x11\x01"
WRITE_MUTE = b"\x14\x00"
WRITE_VOLUME = b"\x13\x2a"
WRITE_VOLUME_UP = b"\x14\x01"
WRITE_VOLUME_DOWN = b"\x14\x02"
WRITE_SOURCE = b"\x13\x01"

# Read commands
READ_POWER = b"\x11\x00"
READ_MUTE = b"\x14\x00"
READ_VOLUME = b"\x14\x03"
READ_SOURCE = b"\x13\x01"

POWER_OFF = 0
POWER_ON = 1
POWER_WARMING = 2
POWER_COOLING = 3

VOLUME_MAX = 20

# Source name -> source code (used for both writing and reading the source)
SOURCES = {
    "VGA1": 0x00,
    "HDMI1": 0x03,
    "Composite": 0x05,
    "S-Video": 0x06,
    "HDMI2": 0x07,
    "VGA2": 0x08,
    "HDMI3": 0x09,
    "DVI": 0x0A,
    "Component": 0x0B,
    "HDbaseT": 0x0C,
    "HDMI4/MHL": 0x0E,
    "USB-C": 0x0F,
    "SmartSystem": 0x10,
    "USB1": 0x1A,
    "LAN/WiFi": 0x1B,
    "USBDisplay": 0x1C,
    "USB2": 0x1E,
}
SOURCE_NAMES = {code: name for name, code in SOURCES.items()}

TYPE_UNAVAILABLE = 0x00
TYPE_ACK = 0x03
TYPE_REPLY = 0x05
TYPE_WRITE = 0x06
TYPE_READ = 0x07

HEADER_LENGTH = 5


class ProjectorError(Exception):
    """Raised when the projector can't be reached or doesn't answer."""


def checksum(data: bytes) -> int:
    return sum(data[1:]) & 0xFF


def packet(packet_type: int, payload: bytes) -> bytes:
    """Build a packet including header and checksum."""
    data = (
        bytes([packet_type, 0x14, 0x00]) + len(payload).to_bytes(2, "little") + payload
    )
    return data + bytes([checksum(data)])


def write_packet(command: bytes, value: int = 0) -> bytes:
    return packet(TYPE_WRITE, b"\x34" + command + bytes([value]))


def read_packet(command: bytes) -> bytes:
    return packet(TYPE_READ, b"\x34\x00\x00" + command)


class ProjectorClient:
    def __init__(
        self,
        host: str,
        port: int = PORT,
        timeout: float = 5.0,
        command_gap: float = 0.2,
    ):
        self._host = host
        self._port = port
        self._timeout = timeout
        # Projectors get confused by commands sent back to back
        self._command_gap = command_gap
        self._last_command = 0.0
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._lock = asyncio.Lock()

    @property
    def connected(self) -> bool:
        return self._writer is not None and not self._writer.is_closing()

    async def _connect(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        if self._reader is None or self._writer is None or not self.connected:
            try:
                self._reader, self._writer = await asyncio.wait_for(
                    asyncio.open_connection(self._host, self._port),
                    timeout=self._timeout,
                )
            except (OSError, TimeoutError) as err:
                self._reader = self._writer = None
                raise ProjectorError(
                    f"Unable to connect to {self._host}:{self._port}: {err}"
                ) from err
        return self._reader, self._writer

    async def close(self):
        writer, self._reader, self._writer = self._writer, None, None
        if writer is not None:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def _transact(self, data: bytes) -> tuple[int, bytes]:
        """Send a packet and return the type and payload of the reply."""
        async with self._lock:
            loop = asyncio.get_running_loop()
            wait = self._last_command + self._command_gap - loop.time()
            if wait > 0:
                await asyncio.sleep(wait)

            reader, writer = await self._connect()
            _LOGGER.debug("Projector send %s", data.hex(" "))
            try:
                writer.write(data)
                await writer.drain()
                reply = await asyncio.wait_for(
                    self._read_packet(reader), timeout=self._timeout
                )
            except (TimeoutError, asyncio.IncompleteReadError, OSError) as err:
                await self.close()
                raise ProjectorError(
                    f"No valid reply to {data.hex(' ')}: {err!r}"
                ) from err
            finally:
                self._last_command = loop.time()
            _LOGGER.debug("Projector recv %s", reply.hex(" "))

            if reply[1:3] != b"\x14\x00" or reply[-1] != checksum(reply[:-1]):
                await self.close()
                raise ProjectorError(f"Malformed reply {reply.hex(' ')}")
            return reply[0], reply[HEADER_LENGTH:-1]

    @staticmethod
    async def _read_packet(reader: asyncio.StreamReader) -> bytes:
        header = await reader.readexactly(HEADER_LENGTH)
        length = int.from_bytes(header[3:5], "little")
        return header + await reader.readexactly(length + 1)

    async def write(self, command: bytes, value: int = 0) -> bool:
        """Send a write command. Returns False if the projector rejected it."""
        reply_type, _ = await self._transact(write_packet(command, value))
        return reply_type == TYPE_ACK

    async def read(self, command: bytes) -> int | None:
        """Send a read command. Returns None if it is not available right now."""
        reply_type, payload = await self._transact(read_packet(command))
        if reply_type != TYPE_REPLY or len(payload) < 3:
            return None
        return int.from_bytes(payload[2:], "little")
