from __future__ import annotations

import re
import socket
import struct
from typing import Any

from .i18n import t

_AREA_ALIASES = {
    "HR": "HR",
    "HOLD": "HR",
    "HOLDING": "HR",
    "IR": "IR",
    "INPUT": "IR",
    "C": "C",
    "COIL": "C",
    "DI": "DI",
    "DISCRETE": "DI",
}
_ADDR_RE = re.compile(
    r"^(?P<area>[A-Za-z]+)\s*:?\s*(?P<offset>\d+)(?:\.(?P<bit>\d{1,2}))?$"
)
_ERROR_TEXT = {
    1: "illegal function",
    2: "illegal data address",
    3: "illegal data value",
    4: "slave device failure",
    5: "acknowledge",
    6: "slave device busy",
    8: "memory parity error",
    10: "gateway path unavailable",
    11: "gateway target failed to respond",
}


class ModbusError(Exception):
    pass


def parse_modbus_address(address: str) -> dict:
    """Parses HR:0, IR:10, C:5, DI:3 (bit suffix allowed for registers) or
    classic references such as 40001 / 30001 / 10001 / 00001."""
    text = address.strip()
    if not text:
        raise ValueError(t("err.modbus_addr", addr=address))

    if text.isdigit():
        value = int(text)
        if 1 <= value <= 9999:
            return {"area": "C", "offset": value - 1, "bit": None}
        if 10001 <= value <= 19999:
            return {"area": "DI", "offset": value - 10001, "bit": None}
        if 30001 <= value <= 39999:
            return {"area": "IR", "offset": value - 30001, "bit": None}
        if 40001 <= value <= 49999:
            return {"area": "HR", "offset": value - 40001, "bit": None}

    match = _ADDR_RE.match(text)
    if match:
        alias = _AREA_ALIASES.get(match.group("area").upper())
        if alias is not None:
            offset = int(match.group("offset"))
            if offset > 65535:
                raise ValueError(t("err.modbus_addr", addr=address))
            bit = match.group("bit")
            bit_value = None if bit is None else int(bit)
            if bit_value is not None and bit_value > 15:
                raise ValueError(t("err.modbus_addr", addr=address))
            return {"area": alias, "offset": offset, "bit": bit_value}

    raise ValueError(t("err.modbus_addr", addr=address))


def _order_bytes(regs: list[int], order: str) -> bytes:
    r0, r1 = regs[0] & 0xFFFF, regs[1] & 0xFFFF
    if order == "BADC":
        seq = (r0 & 0xFF, r0 >> 8, r1 & 0xFF, r1 >> 8)
    elif order == "CDAB":
        seq = (r1 >> 8, r1 & 0xFF, r0 >> 8, r0 & 0xFF)
    elif order == "DCBA":
        seq = (r1 & 0xFF, r1 >> 8, r0 & 0xFF, r0 >> 8)
    else:  # ABCD
        seq = (r0 >> 8, r0 & 0xFF, r1 >> 8, r1 & 0xFF)
    return bytes(seq)


def decode_registers(regs: list[int], dtype: str, order: str = "ABCD") -> Any:
    if dtype == "Byte":
        return int(regs[0]) & 0xFF
    if dtype == "Int":
        return struct.unpack(">h", struct.pack(">H", int(regs[0]) & 0xFFFF))[0]
    if dtype == "Word":
        return int(regs[0]) & 0xFFFF
    if dtype == "String":
        raw = b"".join(struct.pack(">H", int(r) & 0xFFFF) for r in regs)
        raw = raw.split(b"\x00", 1)[0]
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("latin-1")
    if len(regs) < 2:
        raise ModbusError("not enough registers for " + dtype)
    raw = _order_bytes(regs, order)
    fmt = {"DInt": ">i", "DWord": ">I", "Real": ">f"}.get(dtype, ">f")
    return struct.unpack(fmt, raw)[0]


def register_count(dtype: str, length: int = 0) -> int:
    if dtype == "String":
        return max(1, min(125, (max(1, length) + 1) // 2))
    if dtype in ("Byte", "Int", "Word"):
        return 1
    return 2


def _recv_exact(sock: socket.socket, size: int) -> bytes:
    data = b""
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise ModbusError("connection closed by remote device")
        data += chunk
    return data


class ModbusTcpClient:
    def __init__(
        self, host: str, port: int = 502, unit: int = 1, timeout: float = 5.0
    ) -> None:
        self.host = host
        self.port = port
        self.unit = unit
        self.timeout = timeout
        self._sock: socket.socket | None = None
        self._tid = 0

    def connect(self) -> None:
        self.close()
        timeout = max(0.5, float(self.timeout))
        self._sock = socket.create_connection(
            (self.host, self.port), timeout=timeout
        )
        self._sock.settimeout(timeout)

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def _request(self, function: int, payload: bytes, expect: int) -> bytes:
        if self._sock is None:
            raise ModbusError("not connected")
        self._tid = (self._tid + 1) % 65536
        pdu = bytes([function]) + payload
        frame = struct.pack(
            ">HHHB", self._tid, 0, len(pdu) + 1, self.unit
        ) + pdu
        try:
            self._sock.sendall(frame)
            header = _recv_exact(self._sock, 7)
        except (OSError, ModbusError) as exc:
            self.close()
            raise ModbusError(str(exc)) from exc
        tid, protocol, length, _unit = struct.unpack(">HHHB", header)
        if protocol != 0 or tid != self._tid or not 2 <= length <= 254:
            self.close()
            raise ModbusError("invalid Modbus response header")
        try:
            body = _recv_exact(self._sock, length - 1)
        except (OSError, ModbusError) as exc:
            self.close()
            raise ModbusError(str(exc)) from exc
        if body[0] == (function | 0x80):
            code = body[1] if len(body) > 1 else 0
            raise ModbusError(
                t(
                    "err.modbus_exc",
                    code=code,
                    text=_ERROR_TEXT.get(code, "unknown error"),
                )
            )
        data = body[1:]
        if len(data) < expect:
            raise ModbusError("incomplete Modbus response")
        return data

    def read_coils(self, offset: int, count: int) -> list[bool]:
        data = self._request(
            1, struct.pack(">HH", offset, count), 1 + (count + 7) // 8
        )
        bits: list[bool] = []
        for byte in data[1 : 1 + (count + 7) // 8]:
            for bit in range(8):
                if len(bits) >= count:
                    break
                bits.append(bool(byte & (1 << bit)))
        return bits

    def read_discrete_inputs(self, offset: int, count: int) -> list[bool]:
        data = self._request(
            2, struct.pack(">HH", offset, count), 1 + (count + 7) // 8
        )
        bits: list[bool] = []
        for byte in data[1 : 1 + (count + 7) // 8]:
            for bit in range(8):
                if len(bits) >= count:
                    break
                bits.append(bool(byte & (1 << bit)))
        return bits

    def _read_registers(self, function: int, offset: int, count: int) -> list[int]:
        data = self._request(
            function, struct.pack(">HH", offset, count), count * 2 + 1
        )
        byte_count = data[0]
        payload = data[1 : 1 + byte_count]
        if len(payload) < count * 2:
            raise ModbusError("incomplete register data")
        return list(struct.unpack(">" + "H" * count, payload[: count * 2]))

    def read_holding_registers(self, offset: int, count: int) -> list[int]:
        return self._read_registers(3, offset, count)

    def read_input_registers(self, offset: int, count: int) -> list[int]:
        return self._read_registers(4, offset, count)


def read_tag(client: ModbusTcpClient, tag, order: str = "ABCD") -> Any:
    spec = parse_modbus_address(tag.address)
    area = spec["area"]
    bit = spec["bit"]
    dtype = tag.dtype

    if dtype == "String" and (area not in ("HR", "IR") or bit is not None):
        raise ModbusError(t("err.modbus_string_area", addr=tag.address))
    if bit is not None and dtype != "Bool":
        raise ModbusError(t("err.modbus_bit_dtype", addr=tag.address))

    if area in ("C", "DI"):
        reader = client.read_coils if area == "C" else client.read_discrete_inputs
        return bool(reader(spec["offset"], 1)[0])

    if dtype == "Bool":
        regs = (
            client.read_holding_registers(spec["offset"], 1)
            if area == "HR"
            else client.read_input_registers(spec["offset"], 1)
        )
        return bool(int(regs[0]) & (1 << (bit or 0)))

    if dtype == "String":
        count = register_count(dtype, tag.length)
        regs = (
            client.read_holding_registers(spec["offset"], count)
            if area == "HR"
            else client.read_input_registers(spec["offset"], count)
        )
        return decode_registers(regs, dtype, order)

    count = register_count(dtype)
    regs = (
        client.read_holding_registers(spec["offset"], count)
        if area == "HR"
        else client.read_input_registers(spec["offset"], count)
    )
    return decode_registers(regs, dtype, order)
