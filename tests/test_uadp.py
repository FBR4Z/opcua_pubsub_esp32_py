"""
Testes de ida e volta do UADP (src/opcua_uadp.py) no CPython, sem hardware.

Rodar a partir da raiz do repositório:
    python3 tests/test_uadp.py

O MicroPython usa ustruct/ujson; aqui eles são trocados pelos módulos
padrão do CPython antes de importar a biblioteca.
"""

import struct
import sys
import time
import os

sys.modules.setdefault("ustruct", struct)
try:
    import ujson  # noqa: F401
except ImportError:
    import json
    sys.modules["ujson"] = json
for _name, _fn in (("ticks_ms", lambda: int(time.time() * 1000)),
                   ("ticks_us", lambda: int(time.time() * 1000000)),
                   ("ticks_diff", lambda a, b: a - b)):
    if not hasattr(time, _name):
        setattr(time, _name, _fn)

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from opcua_uadp import (OPCUATypes, StatusCode, UADPDataSetFlags,  # noqa: E402
                        UADPDataSetMessage, UADPEncoder, UADPNetworkMessage)

# GUID registrado na validação com o OpcCmd (benchmarks/benchmark_leve.py)
DATASET_CLASS_ID = bytes([
    0x94, 0x97, 0xe7, 0xea, 0xf7, 0x1a, 0x96, 0x4f,
    0x84, 0x01, 0x40, 0x96, 0xcd, 0x1d, 0x89, 0x08
])

BENCH_FIELDS = [
    ("Val_F32_A", 25.5, OPCUATypes.FLOAT),
    ("Val_F32_B", 1013.25, OPCUATypes.FLOAT),
    ("Val_I32_C", 42, OPCUATypes.INT32),
]


def reference_interop_bytes(publisher_id, writer_id, fields):
    """Cópia byte a byte do encode_uadp_interop original (validado no OpcCmd)."""
    buf = bytearray()
    buf.append(0xD1)
    buf.append(0x0C)
    pub = publisher_id.encode("utf-8")
    buf.extend(struct.pack("<i", len(pub)))
    buf.extend(pub)
    buf.extend(DATASET_CLASS_ID)
    buf.append(0x01)
    buf.extend(struct.pack("<H", writer_id))
    buf.append(0x01)
    buf.extend(struct.pack("<H", len(fields)))
    for _, value, type_id in fields:
        buf.append(type_id)
        buf.extend(UADPEncoder.encode_value(value, type_id))
    return bytes(buf)


def build(publisher_id="ESP32-Bench", writer_id=1000, fields=BENCH_FIELDS, **opts):
    msg = UADPNetworkMessage(publisher_id, dataset_class_id=opts.pop("dataset_class_id", DATASET_CLASS_ID))
    for k, v in opts.items():
        setattr(msg, k, v)
    ds = UADPDataSetMessage(writer_id)
    for name, value, type_id in fields:
        ds.add_field(name, value, type_id)
    msg.add_dataset_message(ds)
    return msg


def approx(a, b):
    return abs(a - b) < 1e-3


def check_values(ds, expected):
    values = ds.get_values()
    assert len(values) == len(expected), (values, expected)
    for got, (_, want, type_id) in zip(values, expected):
        if type_id in (OPCUATypes.FLOAT, OPCUATypes.DOUBLE):
            assert approx(got, want), (got, want)
        else:
            assert got == want, (got, want)


def test_encode_matches_validated_format():
    b = build().encode()
    assert b == reference_interop_bytes("ESP32-Bench", 1000, BENCH_FIELDS)
    # 54 bytes, como no relatório de benchmark (3 campos, "ESP32-Bench")
    assert len(b) == 54, len(b)
    assert build(publisher_id="ESP32").encode() == reference_interop_bytes("ESP32", 1000, BENCH_FIELDS)


def test_decode_validated_format():
    raw = reference_interop_bytes("ESP32-Bench", 1000, BENCH_FIELDS)
    msg = UADPNetworkMessage.decode(raw)
    assert msg is not None, UADPNetworkMessage.last_error
    assert msg.publisher_id == "ESP32-Bench"
    assert msg.dataset_class_id == DATASET_CLASS_ID
    assert msg._writer_ids == [1000]
    assert len(msg.dataset_messages) == 1
    ds = msg.dataset_messages[0]
    assert ds.dataset_writer_id == 1000
    assert ds.field_encoding == UADPDataSetFlags.FIELD_ENCODING_VARIANT
    check_values(ds, BENCH_FIELDS)
    assert [f[2] for f in ds.fields] == [OPCUATypes.FLOAT, OPCUATypes.FLOAT, OPCUATypes.INT32]


def test_field_names_from_metadata():
    raw = build().encode()
    msg = UADPNetworkMessage.decode(raw, field_names={1000: ["A", "B", "C"]})
    assert msg.dataset_messages[0].get_field("C") == 42


def test_group_header_and_sequence_numbers():
    msg = build(include_group_header=True, writer_group_id=100, sequence_number=7)
    msg.dataset_messages[0].include_sequence_number = True
    msg.dataset_messages[0].sequence_number = 7
    raw = msg.encode()
    assert raw[0] == 0xF1  # versão 1 + PublisherId + Group + Payload + Ext1
    d = UADPNetworkMessage.decode(raw)
    assert d is not None, UADPNetworkMessage.last_error
    assert d.writer_group_id == 100
    assert d.sequence_number == 7
    assert d.network_message_number == 1
    assert d._ds_count == 1, d._ds_count
    assert d.dataset_messages[0].sequence_number == 7
    check_values(d.dataset_messages[0], BENCH_FIELDS)


def test_many_dataset_messages():
    msg = UADPNetworkMessage(0x1234)  # PublisherId UInt16
    a = UADPDataSetMessage(10)
    a.add_field("x", True, OPCUATypes.BOOLEAN)
    a.add_field("s", "olá", OPCUATypes.STRING)
    b = UADPDataSetMessage(11)
    b.add_field("d", 3.14159, OPCUATypes.DOUBLE)
    b.add_field("u", 4000000000, OPCUATypes.UINT32)
    b.add_field("g", DATASET_CLASS_ID, OPCUATypes.GUID)
    msg.add_dataset_message(a)
    msg.add_dataset_message(b)
    d = UADPNetworkMessage.decode(msg.encode())
    assert d is not None, UADPNetworkMessage.last_error
    assert d.publisher_id == 0x1234
    assert d._writer_ids == [10, 11]
    assert d.dataset_messages[0].get_values() == [True, "olá"]
    v = d.dataset_messages[1].get_values()
    assert approx(v[0], 3.14159) and v[1] == 4000000000 and v[2] == DATASET_CLASS_ID


def test_publisher_id_types():
    for pid in (5, 300, 70000, 2 ** 40, "nome"):
        msg = build(publisher_id=pid, dataset_class_id=None)
        raw = msg.encode()
        d = UADPNetworkMessage.decode(raw)
        assert d is not None, (pid, UADPNetworkMessage.last_error)
        assert d.publisher_id == pid, (pid, d.publisher_id)
        if pid == 5:
            assert raw[0] & 0x80 == 0  # Byte dispensa ExtendedFlags1


def test_rawdata_needs_schema():
    msg = build()
    msg.dataset_messages[0].field_encoding = UADPDataSetFlags.FIELD_ENCODING_RAWDATA
    raw = msg.encode()
    assert UADPNetworkMessage.decode(raw) is None
    assert "RawData" in UADPNetworkMessage.last_error
    types = {1000: [t for _, _, t in BENCH_FIELDS]}
    d = UADPNetworkMessage.decode(raw, raw_field_types=types)
    assert d is not None, UADPNetworkMessage.last_error
    check_values(d.dataset_messages[0], BENCH_FIELDS)


def test_datavalue_encoding():
    msg = build()
    msg.dataset_messages[0].field_encoding = UADPDataSetFlags.FIELD_ENCODING_DATAVALUE
    d = UADPNetworkMessage.decode(msg.encode())
    assert d is not None, UADPNetworkMessage.last_error
    check_values(d.dataset_messages[0], BENCH_FIELDS)
    assert d.dataset_messages[0].field_status == [StatusCode.GOOD] * 3


def test_encode_minimal():
    msg = build()
    raw = msg.encode_minimal()
    d = UADPNetworkMessage.decode(raw)
    assert d is not None, UADPNetworkMessage.last_error
    assert d.dataset_class_id is None
    check_values(d.dataset_messages[0], BENCH_FIELDS)
    assert msg.dataset_class_id == DATASET_CLASS_ID  # restaurado


def test_rejects_bad_input():
    raw = build().encode()
    assert UADPNetworkMessage.decode(raw[:-3]) is None  # truncada
    assert UADPNetworkMessage.decode(b"\x02\x00") is None  # versão 2
    secured = bytearray(raw)
    secured[1] |= 0x10  # bit de segurança no ExtendedFlags1
    assert UADPNetworkMessage.decode(bytes(secured)) is None
    assert "segurança" in UADPNetworkMessage.last_error


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print("ok   " + name)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print("FAIL " + name + ": " + repr(e))
    print("%d/%d passaram" % (len(tests) - failed, len(tests)))
    sys.exit(1 if failed else 0)
