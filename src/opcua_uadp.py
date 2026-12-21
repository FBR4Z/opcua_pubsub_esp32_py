"""
OPC UA PubSub UADP Encoding - MicroPython Implementation
Implementação do OPC UA Part 14 (PubSub) com UADP Binary Encoding para ESP32

Autor: Fábio
Projeto: Dissertação de Mestrado - UEA
Versão: 1.0 - UADP Binary Encoding

Referências:
- OPC UA Part 14: PubSub (IEC 62541-14)
- OPC UA Part 6: Mappings (Binary encoding)

Este módulo complementa opcua_pubsub.py (JSON) com encoding binário UADP.
"""

import ustruct
import time

# =============================================================================
# Constantes OPC UA (Part 6 - Built-in Types)
# =============================================================================

class OPCUATypes:
    """Identificadores de tipos OPC UA Part 6."""
    BOOLEAN = 1
    SBYTE = 2
    BYTE = 3
    INT16 = 4
    UINT16 = 5
    INT32 = 6
    UINT32 = 7
    INT64 = 8
    UINT64 = 9
    FLOAT = 10
    DOUBLE = 11
    STRING = 12
    DATETIME = 13
    GUID = 14
    BYTESTRING = 15
    
    # Mapeamento Python → OPC UA
    @staticmethod
    def from_python(value):
        """Infere tipo OPC UA a partir de valor Python."""
        if isinstance(value, bool):
            return OPCUATypes.BOOLEAN
        elif isinstance(value, int):
            if -128 <= value <= 127:
                return OPCUATypes.SBYTE
            elif -32768 <= value <= 32767:
                return OPCUATypes.INT16
            elif -2147483648 <= value <= 2147483647:
                return OPCUATypes.INT32
            else:
                return OPCUATypes.INT64
        elif isinstance(value, float):
            return OPCUATypes.FLOAT
        elif isinstance(value, str):
            return OPCUATypes.STRING
        elif isinstance(value, bytes):
            return OPCUATypes.BYTESTRING
        else:
            return OPCUATypes.STRING  # Fallback


# =============================================================================
# StatusCode (mesmo do JSON, para compatibilidade)
# =============================================================================

class StatusCode:
    """Códigos de status OPC UA Part 4."""
    GOOD = 0x00000000
    UNCERTAIN = 0x40000000
    BAD = 0x80000000
    BAD_SENSOR_FAILURE = 0x80B10000
    BAD_COMMUNICATION_ERROR = 0x80C00000
    BAD_OUT_OF_RANGE = 0x803C0000
    
    @staticmethod
    def is_good(code):
        return (code & 0xC0000000) == 0x00000000


# =============================================================================
# UADP Network Message Flags (Part 14, Table 75)
# =============================================================================

class UADPFlags:
    """
    Flags do cabeçalho da UADP NetworkMessage (Part 14, §7.2.2.2).

    Byte UADPVersion/Flags:
      bits 0-3  UADPVersion (= 1)
      bit 4     PublisherId presente
      bit 5     GroupHeader presente
      bit 6     PayloadHeader presente
      bit 7     ExtendedFlags1 presente
    """
    VERSION_MASK = 0x0F
    PUBLISHER_ID_ENABLED = 0x10
    GROUP_HEADER_ENABLED = 0x20
    PAYLOAD_HEADER_ENABLED = 0x40
    EXTENDED_FLAGS1_ENABLED = 0x80

    # ExtendedFlags1, bits 0-2: tipo do PublisherId
    # (sem ExtendedFlags1, o PublisherId é Byte)
    PUBLISHER_ID_TYPE_MASK = 0x07
    PUBLISHER_ID_BYTE = 0x00
    PUBLISHER_ID_UINT16 = 0x01
    PUBLISHER_ID_UINT32 = 0x02
    PUBLISHER_ID_UINT64 = 0x03
    PUBLISHER_ID_STRING = 0x04

    # ExtendedFlags1, bits 3-7
    EXT1_DATASET_CLASS_ID = 0x08
    EXT1_SECURITY = 0x10
    EXT1_TIMESTAMP = 0x20
    EXT1_PICOSECONDS = 0x40
    EXT1_EXTENDED_FLAGS2 = 0x80

    # ExtendedFlags2
    EXT2_CHUNK = 0x01
    EXT2_PROMOTED_FIELDS = 0x02
    EXT2_MESSAGE_TYPE_MASK = 0x1C   # bits 2-4; 000 = DataSetMessage

    # GroupFlags (GroupHeader)
    GROUP_WRITER_GROUP_ID = 0x01
    GROUP_GROUP_VERSION = 0x02
    GROUP_NETWORK_MESSAGE_NUMBER = 0x04
    GROUP_SEQUENCE_NUMBER = 0x08


class UADPDataSetFlags:
    """
    Flags do cabeçalho da DataSetMessage (Part 14, §7.2.2.3.4).

    DataSetFlags1:
      bit 0     Valid
      bits 1-2  FieldEncoding (00 Variant, 01 RawData, 10 DataValue)
      bit 3     DataSetMessageSequenceNumber presente
      bit 4     Status presente
      bit 5     ConfigurationVersionMajorVersion presente
      bit 6     ConfigurationVersionMinorVersion presente
      bit 7     DataSetFlags2 presente
    DataSetFlags2:
      bits 0-3  tipo (0 KeyFrame, 1 DeltaFrame, 2 Event, 3 KeepAlive)
      bit 4     Timestamp presente
      bit 5     PicoSeconds presente
    """
    VALID = 0x01
    FIELD_ENCODING_VARIANT = 0x00
    FIELD_ENCODING_RAWDATA = 0x01
    FIELD_ENCODING_DATAVALUE = 0x02
    FIELD_ENCODING_MASK = 0x06
    SEQUENCE_NUMBER_ENABLED = 0x08
    STATUS_ENABLED = 0x10
    CONFIG_VERSION_MAJOR_ENABLED = 0x20
    CONFIG_VERSION_MINOR_ENABLED = 0x40
    FLAGS2_ENABLED = 0x80

    # DataSetFlags2
    MESSAGE_TYPE_MASK = 0x0F
    KEY_FRAME = 0x00
    DELTA_FRAME = 0x01
    EVENT = 0x02
    KEEP_ALIVE = 0x03
    TIMESTAMP_ENABLED = 0x10
    PICOSECONDS_ENABLED = 0x20


# =============================================================================
# UADP Binary Encoder
# =============================================================================

class UADPEncoder:
    """Encoder para valores OPC UA em formato binário."""
    
    @staticmethod
    def encode_boolean(value):
        """Codifica Boolean (1 byte)."""
        return ustruct.pack('<B', 1 if value else 0)
    
    @staticmethod
    def encode_sbyte(value):
        """Codifica SByte (-128 a 127)."""
        return ustruct.pack('<b', value)
    
    @staticmethod
    def encode_byte(value):
        """Codifica Byte (0 a 255)."""
        return ustruct.pack('<B', value)
    
    @staticmethod
    def encode_int16(value):
        """Codifica Int16."""
        return ustruct.pack('<h', value)
    
    @staticmethod
    def encode_uint16(value):
        """Codifica UInt16."""
        return ustruct.pack('<H', value)
    
    @staticmethod
    def encode_int32(value):
        """Codifica Int32."""
        return ustruct.pack('<i', value)
    
    @staticmethod
    def encode_uint32(value):
        """Codifica UInt32."""
        return ustruct.pack('<I', value)
    
    @staticmethod
    def encode_int64(value):
        """Codifica Int64."""
        return ustruct.pack('<q', value)
    
    @staticmethod
    def encode_uint64(value):
        """Codifica UInt64."""
        return ustruct.pack('<Q', value)
    
    @staticmethod
    def encode_float(value):
        """Codifica Float (32-bit IEEE 754)."""
        return ustruct.pack('<f', value)
    
    @staticmethod
    def encode_double(value):
        """Codifica Double (64-bit IEEE 754)."""
        return ustruct.pack('<d', value)
    
    @staticmethod
    def encode_string(value):
        """Codifica String (length-prefixed UTF-8)."""
        if value is None:
            return ustruct.pack('<i', -1)  # Null string
        encoded = value.encode('utf-8')
        return ustruct.pack('<i', len(encoded)) + encoded
    
    @staticmethod
    def encode_datetime(timestamp=None):
        """
        Codifica DateTime como Windows FILETIME.
        100-nanosecond intervals since January 1, 1601.
        """
        if timestamp is None:
            # Usa tempo atual
            # MicroPython time.time() retorna segundos desde 2000-01-01
            # Precisamos converter para FILETIME
            # Diferença 1601 → 2000 = 12591158400 segundos
            EPOCH_DIFF = 12591158400 + 946684800  # 1601→1970 + 1970→2000
            try:
                secs = time.time() + 946684800  # Converte para Unix epoch
                filetime = (secs + 11644473600) * 10000000  # Para FILETIME
            except:
                filetime = 0
        else:
            filetime = timestamp
        
        return ustruct.pack('<Q', int(filetime))
    
    @staticmethod
    def encode_bytestring(value):
        """Codifica ByteString (length-prefixed bytes)."""
        if value is None:
            return ustruct.pack('<i', -1)
        return ustruct.pack('<i', len(value)) + value
    
    @staticmethod
    def encode_guid(value):
        """Codifica Guid (16 bytes, já na ordem do fio)."""
        if len(value) != 16:
            raise ValueError("Guid deve ter 16 bytes")
        return bytes(value)

    @staticmethod
    def encode_status_code(code):
        """Codifica StatusCode (UInt32)."""
        return ustruct.pack('<I', code)
    
    @staticmethod
    def encode_value(value, type_id=None):
        """
        Codifica valor automaticamente baseado no tipo.
        
        Args:
            value: Valor Python
            type_id: OPCUATypes (opcional, infere se não fornecido)
        
        Returns:
            bytes: Valor codificado
        """
        if type_id is None:
            type_id = OPCUATypes.from_python(value)
        
        encoders = {
            OPCUATypes.BOOLEAN: UADPEncoder.encode_boolean,
            OPCUATypes.SBYTE: UADPEncoder.encode_sbyte,
            OPCUATypes.BYTE: UADPEncoder.encode_byte,
            OPCUATypes.INT16: UADPEncoder.encode_int16,
            OPCUATypes.UINT16: UADPEncoder.encode_uint16,
            OPCUATypes.INT32: UADPEncoder.encode_int32,
            OPCUATypes.UINT32: UADPEncoder.encode_uint32,
            OPCUATypes.INT64: UADPEncoder.encode_int64,
            OPCUATypes.UINT64: UADPEncoder.encode_uint64,
            OPCUATypes.FLOAT: UADPEncoder.encode_float,
            OPCUATypes.DOUBLE: UADPEncoder.encode_double,
            OPCUATypes.STRING: UADPEncoder.encode_string,
            OPCUATypes.DATETIME: UADPEncoder.encode_datetime,
            OPCUATypes.GUID: UADPEncoder.encode_guid,
            OPCUATypes.BYTESTRING: UADPEncoder.encode_bytestring,
        }
        
        encoder = encoders.get(type_id)
        if encoder:
            return encoder(value)
        else:
            # Fallback: tenta como string
            return UADPEncoder.encode_string(str(value))


# =============================================================================
# UADP Binary Decoder
# =============================================================================

class UADPDecoder:
    """Decoder para valores OPC UA em formato binário."""
    
    @staticmethod
    def decode_boolean(data, offset=0):
        """Decodifica Boolean."""
        value = ustruct.unpack_from('<B', data, offset)[0]
        return (value != 0, offset + 1)
    
    @staticmethod
    def decode_sbyte(data, offset=0):
        """Decodifica SByte."""
        value = ustruct.unpack_from('<b', data, offset)[0]
        return (value, offset + 1)
    
    @staticmethod
    def decode_byte(data, offset=0):
        """Decodifica Byte."""
        value = ustruct.unpack_from('<B', data, offset)[0]
        return (value, offset + 1)
    
    @staticmethod
    def decode_int16(data, offset=0):
        """Decodifica Int16."""
        value = ustruct.unpack_from('<h', data, offset)[0]
        return (value, offset + 2)
    
    @staticmethod
    def decode_uint16(data, offset=0):
        """Decodifica UInt16."""
        value = ustruct.unpack_from('<H', data, offset)[0]
        return (value, offset + 2)
    
    @staticmethod
    def decode_int32(data, offset=0):
        """Decodifica Int32."""
        value = ustruct.unpack_from('<i', data, offset)[0]
        return (value, offset + 4)
    
    @staticmethod
    def decode_uint32(data, offset=0):
        """Decodifica UInt32."""
        value = ustruct.unpack_from('<I', data, offset)[0]
        return (value, offset + 4)
    
    @staticmethod
    def decode_int64(data, offset=0):
        """Decodifica Int64."""
        value = ustruct.unpack_from('<q', data, offset)[0]
        return (value, offset + 8)
    
    @staticmethod
    def decode_uint64(data, offset=0):
        """Decodifica UInt64."""
        value = ustruct.unpack_from('<Q', data, offset)[0]
        return (value, offset + 8)
    
    @staticmethod
    def decode_float(data, offset=0):
        """Decodifica Float."""
        value = ustruct.unpack_from('<f', data, offset)[0]
        return (value, offset + 4)
    
    @staticmethod
    def decode_double(data, offset=0):
        """Decodifica Double."""
        value = ustruct.unpack_from('<d', data, offset)[0]
        return (value, offset + 8)
    
    @staticmethod
    def decode_string(data, offset=0):
        """Decodifica String."""
        length = ustruct.unpack_from('<i', data, offset)[0]
        offset += 4
        if length < 0:
            return (None, offset)
        value = data[offset:offset + length].decode('utf-8')
        return (value, offset + length)
    
    @staticmethod
    def decode_datetime(data, offset=0):
        """Decodifica DateTime (FILETIME)."""
        filetime = ustruct.unpack_from('<Q', data, offset)[0]
        return (filetime, offset + 8)
    
    @staticmethod
    def decode_bytestring(data, offset=0):
        """Decodifica ByteString."""
        length = ustruct.unpack_from('<i', data, offset)[0]
        offset += 4
        if length < 0:
            return (None, offset)
        value = data[offset:offset + length]
        return (value, offset + length)
    
    @staticmethod
    def decode_guid(data, offset=0):
        """Decodifica Guid (16 bytes)."""
        value = bytes(data[offset:offset + 16])
        if len(value) != 16:
            raise ValueError("Guid truncado")
        return (value, offset + 16)

    @staticmethod
    def decode_value(data, type_id, offset=0):
        """Decodifica valor baseado no tipo."""
        decoders = {
            OPCUATypes.BOOLEAN: UADPDecoder.decode_boolean,
            OPCUATypes.SBYTE: UADPDecoder.decode_sbyte,
            OPCUATypes.BYTE: UADPDecoder.decode_byte,
            OPCUATypes.INT16: UADPDecoder.decode_int16,
            OPCUATypes.UINT16: UADPDecoder.decode_uint16,
            OPCUATypes.INT32: UADPDecoder.decode_int32,
            OPCUATypes.UINT32: UADPDecoder.decode_uint32,
            OPCUATypes.INT64: UADPDecoder.decode_int64,
            OPCUATypes.UINT64: UADPDecoder.decode_uint64,
            OPCUATypes.FLOAT: UADPDecoder.decode_float,
            OPCUATypes.DOUBLE: UADPDecoder.decode_double,
            OPCUATypes.STRING: UADPDecoder.decode_string,
            OPCUATypes.DATETIME: UADPDecoder.decode_datetime,
            OPCUATypes.GUID: UADPDecoder.decode_guid,
            OPCUATypes.BYTESTRING: UADPDecoder.decode_bytestring,
        }
        
        decoder = decoders.get(type_id)
        if decoder:
            return decoder(data, offset)
        else:
            raise ValueError(f"Tipo não suportado: {type_id}")


# =============================================================================
# UADP DataValue (com metadados)
# =============================================================================

class UADPDataValue:
    """
    DataValue UADP com valor, status e timestamp.
    Formato mais compacto que JSON.
    """
    
    def __init__(self, value, type_id=None, status_code=StatusCode.GOOD, 
                 source_timestamp=None):
        self.value = value
        self.type_id = type_id or OPCUATypes.from_python(value)
        self.status_code = status_code
        self.source_timestamp = source_timestamp
    
    def encode(self, include_status=False, include_timestamp=False):
        """
        Codifica DataValue.
        
        Args:
            include_status: Incluir StatusCode (4 bytes extra)
            include_timestamp: Incluir SourceTimestamp (8 bytes extra)
        """
        buffer = bytearray()
        
        # Encoding mask (1 byte)
        mask = 0x01  # Value present
        if include_status and self.status_code != StatusCode.GOOD:
            mask |= 0x02
        if include_timestamp:
            mask |= 0x04
        buffer.append(mask)
        
        # Value
        buffer.extend(UADPEncoder.encode_value(self.value, self.type_id))
        
        # StatusCode (opcional)
        if mask & 0x02:
            buffer.extend(UADPEncoder.encode_status_code(self.status_code))
        
        # SourceTimestamp (opcional)
        if mask & 0x04:
            buffer.extend(UADPEncoder.encode_datetime(self.source_timestamp))
        
        return bytes(buffer)
    
    def encode_raw(self):
        """Codifica apenas o valor (sem metadados) - mais compacto."""
        return UADPEncoder.encode_value(self.value, self.type_id)
    
    @staticmethod
    def decode(data, type_id, offset=0):
        """Decodifica DataValue."""
        mask = data[offset]
        offset += 1
        
        value = None
        status_code = StatusCode.GOOD
        timestamp = None
        
        if mask & 0x01:
            value, offset = UADPDecoder.decode_value(data, type_id, offset)
        
        if mask & 0x02:
            status_code, offset = UADPDecoder.decode_uint32(data, offset)
        
        if mask & 0x04:
            timestamp, offset = UADPDecoder.decode_datetime(data, offset)
        
        return (UADPDataValue(value, type_id, status_code, timestamp), offset)


# =============================================================================
# UADP DataSetMessage
# =============================================================================

class UADPVariant:
    """
    Variant binário (Part 6, §5.2.2.16): EncodingMask (tipo nos bits 0-5,
    bit 7 = array, bit 6 = dimensões) seguido do valor.
    """

    ARRAY_VALUES = 0x80
    ARRAY_DIMENSIONS = 0x40
    TYPE_MASK = 0x3F

    @staticmethod
    def encode(value, type_id=None):
        if type_id is None:
            type_id = OPCUATypes.from_python(value)
        if value is None:
            return bytes([0])  # Variant nulo
        return bytes([type_id]) + UADPEncoder.encode_value(value, type_id)

    @staticmethod
    def decode(data, offset=0):
        """Retorna (valor, type_id, novo_offset). Arrays viram listas."""
        mask = data[offset]
        offset += 1
        type_id = mask & UADPVariant.TYPE_MASK
        if type_id == 0:
            return (None, 0, offset)
        if mask & UADPVariant.ARRAY_VALUES:
            length, offset = UADPDecoder.decode_int32(data, offset)
            values = []
            for _ in range(max(length, 0)):
                v, offset = UADPDecoder.decode_value(data, type_id, offset)
                values.append(v)
            if mask & UADPVariant.ARRAY_DIMENSIONS:
                ndims, offset = UADPDecoder.decode_int32(data, offset)
                offset += 4 * max(ndims, 0)  # dimensões ignoradas
            return (values, type_id, offset)
        value, offset = UADPDecoder.decode_value(data, type_id, offset)
        return (value, type_id, offset)


class UADPDataSetMessage:
    """
    DataSetMessage em formato UADP binário (Part 14, §7.2.2.3).

    Por padrão usa o formato validado com o OPC Labs OpcCmd:
    DataSetFlags1 = 0x01 (Valid, FieldEncoding Variant), sem número de
    sequência, KeyFrame com FieldCount e um Variant por campo.
    """

    def __init__(self, dataset_writer_id, sequence_number=0):
        self.dataset_writer_id = dataset_writer_id
        self.sequence_number = sequence_number
        self.fields = []  # Lista de (nome, valor, tipo)
        self.field_encoding = UADPDataSetFlags.FIELD_ENCODING_VARIANT
        self.include_sequence_number = False
        self.status = StatusCode.GOOD
        # Preenchidos pelo decode
        self.message_type = UADPDataSetFlags.KEY_FRAME
        self.valid = True
        self.timestamp = None
        self.field_status = []  # StatusCode por campo (encoding DataValue)

    def add_field(self, name, value, type_id=None):
        """
        Adiciona campo ao DataSet.

        Args:
            name: Nome do campo (não vai no fio; o subscriber usa o
                  DataSetMetaData para saber os nomes)
            value: Valor do campo
            type_id: Tipo OPC UA (opcional, infere automaticamente)
        """
        if type_id is None:
            type_id = OPCUATypes.from_python(value)
        self.fields.append((name, value, type_id))

    def add_data_value(self, name, data_value):
        """Adiciona UADPDataValue."""
        self.fields.append((name, data_value.value, data_value.type_id))

    def encode(self):
        """Codifica a DataSetMessage (KeyFrame) com o field_encoding atual."""
        buffer = bytearray()

        flags1 = UADPDataSetFlags.VALID
        flags1 |= (self.field_encoding << 1) & UADPDataSetFlags.FIELD_ENCODING_MASK
        if self.include_sequence_number:
            flags1 |= UADPDataSetFlags.SEQUENCE_NUMBER_ENABLED
        # KeyFrame sem timestamp: DataSetFlags2 não é necessário
        buffer.append(flags1)

        if self.include_sequence_number:
            buffer.extend(ustruct.pack('<H', self.sequence_number & 0xFFFF))

        if self.field_encoding == UADPDataSetFlags.FIELD_ENCODING_RAWDATA:
            # RawData: sem FieldCount e sem tipo; o subscriber precisa do schema
            for name, value, type_id in self.fields:
                buffer.extend(UADPEncoder.encode_value(value, type_id))
        elif self.field_encoding == UADPDataSetFlags.FIELD_ENCODING_DATAVALUE:
            buffer.extend(ustruct.pack('<H', len(self.fields)))
            for name, value, type_id in self.fields:
                buffer.append(0x01)  # DataValue com Value
                buffer.extend(UADPVariant.encode(value, type_id))
        else:
            # Variant (§7.2.2.3.3.1): FieldCount + Variant por campo
            buffer.extend(ustruct.pack('<H', len(self.fields)))
            for name, value, type_id in self.fields:
                buffer.extend(UADPVariant.encode(value, type_id))

        return bytes(buffer)

    def encode_with_types(self):
        """Mantido por compatibilidade: codificação Variant."""
        saved = self.field_encoding
        self.field_encoding = UADPDataSetFlags.FIELD_ENCODING_VARIANT
        try:
            return self.encode()
        finally:
            self.field_encoding = saved

    @staticmethod
    def decode(data, offset, end, dataset_writer_id=None,
               raw_field_types=None, field_names=None):
        """
        Decodifica uma DataSetMessage de data[offset:end].

        Args:
            raw_field_types: lista de type_ids, obrigatória só para RawData
            field_names: lista de nomes dos campos (opcional; sem ela os
                         campos ficam com nome None)

        Returns:
            UADPDataSetMessage
        """
        msg = UADPDataSetMessage(dataset_writer_id)
        flags1 = data[offset]
        offset += 1
        flags2 = 0
        if flags1 & UADPDataSetFlags.FLAGS2_ENABLED:
            flags2 = data[offset]
            offset += 1

        msg.valid = bool(flags1 & UADPDataSetFlags.VALID)
        msg.field_encoding = (flags1 & UADPDataSetFlags.FIELD_ENCODING_MASK) >> 1
        msg.message_type = flags2 & UADPDataSetFlags.MESSAGE_TYPE_MASK

        if flags1 & UADPDataSetFlags.SEQUENCE_NUMBER_ENABLED:
            msg.sequence_number, offset = UADPDecoder.decode_uint16(data, offset)
            msg.include_sequence_number = True
        if flags2 & UADPDataSetFlags.TIMESTAMP_ENABLED:
            msg.timestamp, offset = UADPDecoder.decode_datetime(data, offset)
        if flags2 & UADPDataSetFlags.PICOSECONDS_ENABLED:
            offset += 2
        if flags1 & UADPDataSetFlags.STATUS_ENABLED:
            # Status da DataSetMessage: UInt16 (bits altos do StatusCode)
            status, offset = UADPDecoder.decode_uint16(data, offset)
            msg.status = status << 16
        if flags1 & UADPDataSetFlags.CONFIG_VERSION_MAJOR_ENABLED:
            offset += 4
        if flags1 & UADPDataSetFlags.CONFIG_VERSION_MINOR_ENABLED:
            offset += 4

        if msg.message_type == UADPDataSetFlags.KEEP_ALIVE:
            return msg
        if msg.message_type not in (UADPDataSetFlags.KEY_FRAME,
                                    UADPDataSetFlags.DELTA_FRAME,
                                    UADPDataSetFlags.EVENT):
            raise ValueError("tipo de DataSetMessage desconhecido: %d" % msg.message_type)

        def name_of(i):
            if field_names and i < len(field_names):
                return field_names[i]
            return None

        enc = msg.field_encoding
        if enc == UADPDataSetFlags.FIELD_ENCODING_RAWDATA:
            if msg.message_type != UADPDataSetFlags.KEY_FRAME:
                raise ValueError("RawData só é suportado em KeyFrame")
            if raw_field_types is None:
                raise ValueError(
                    "RawData exige raw_field_types para o DataSetWriterId %s"
                    % dataset_writer_id)
            for i, type_id in enumerate(raw_field_types):
                value, offset = UADPDecoder.decode_value(data, type_id, offset)
                msg.fields.append((name_of(i), value, type_id))
        elif enc in (UADPDataSetFlags.FIELD_ENCODING_VARIANT,
                     UADPDataSetFlags.FIELD_ENCODING_DATAVALUE):
            count, offset = UADPDecoder.decode_uint16(data, offset)
            delta = msg.message_type == UADPDataSetFlags.DELTA_FRAME
            for i in range(count):
                index = i
                if delta:
                    index, offset = UADPDecoder.decode_uint16(data, offset)
                if enc == UADPDataSetFlags.FIELD_ENCODING_VARIANT:
                    value, type_id, offset = UADPVariant.decode(data, offset)
                    status = StatusCode.GOOD
                else:
                    value, type_id, status, offset = _decode_datavalue(data, offset)
                msg.fields.append((name_of(index), value, type_id))
                msg.field_status.append(status)
        else:
            raise ValueError("FieldEncoding reservado: %d" % enc)

        if offset > end:
            raise ValueError("DataSetMessage passa do tamanho declarado")
        return msg

    def get_field_names(self):
        """Retorna lista de nomes de campos."""
        return [f[0] for f in self.fields]

    def get_values(self):
        """Retorna os valores na ordem do DataSet."""
        return [f[1] for f in self.fields]

    def get_field(self, name):
        """Retorna valor de um campo por nome."""
        for fname, value, type_id in self.fields:
            if fname == name:
                return value
        return None


def _decode_datavalue(data, offset):
    """DataValue binário (Part 6, §5.2.2.17). Retorna (valor, tipo, status, offset)."""
    mask = data[offset]
    offset += 1
    value, type_id, status = None, 0, StatusCode.GOOD
    if mask & 0x01:
        value, type_id, offset = UADPVariant.decode(data, offset)
    if mask & 0x02:
        status, offset = UADPDecoder.decode_uint32(data, offset)
    if mask & 0x04:
        offset += 8  # SourceTimestamp
    if mask & 0x10:
        offset += 2  # SourcePicoseconds
    if mask & 0x08:
        offset += 8  # ServerTimestamp
    if mask & 0x20:
        offset += 2  # ServerPicoseconds
    return (value, type_id, status, offset)


# =============================================================================
# UADP NetworkMessage
# =============================================================================

class UADPNetworkMessage:
    """
    NetworkMessage em formato UADP binário (Part 14, §7.2.2.2).

    Com os valores padrão (PublisherId String, DataSetClassId informado,
    sem GroupHeader, com PayloadHeader, DataSetMessage Variant) o encode()
    gera exatamente o formato validado com o OPC Labs OpcCmd:

        UADPFlags 0xD1 | ExtendedFlags1 0x0C | PublisherId | DataSetClassId
        | Count + DataSetWriterIds | DataSetMessages
    """

    VERSION = 1
    last_error = None  # motivo da última falha de decode()

    def __init__(self, publisher_id, writer_group_id=1, dataset_class_id=None):
        self.publisher_id = publisher_id
        self.writer_group_id = writer_group_id
        self.dataset_class_id = dataset_class_id  # 16 bytes (GUID) ou None
        self.dataset_messages = []
        self.sequence_number = 0
        self.group_version = 0
        self.network_message_number = 1
        self.timestamp = None

        # Configurações de encoding (padrão = formato validado no OpcCmd)
        self.include_group_header = False
        self.include_payload_header = True

        # Preenchidos pelo decode (mantidos por compatibilidade)
        self._raw_payload = b""
        self._writer_ids = []
        self._ds_count = 0

    def add_dataset_message(self, dataset_msg):
        """Adiciona DataSetMessage."""
        self.dataset_messages.append(dataset_msg)

    def _publisher_id_type(self):
        pid = self.publisher_id
        if isinstance(pid, str):
            return UADPFlags.PUBLISHER_ID_STRING
        if not isinstance(pid, int) or pid < 0:
            raise ValueError("PublisherId deve ser str ou inteiro >= 0")
        if pid <= 0xFF:
            return UADPFlags.PUBLISHER_ID_BYTE
        if pid <= 0xFFFF:
            return UADPFlags.PUBLISHER_ID_UINT16
        if pid <= 0xFFFFFFFF:
            return UADPFlags.PUBLISHER_ID_UINT32
        return UADPFlags.PUBLISHER_ID_UINT64

    def encode(self):
        """
        Codifica NetworkMessage completa em UADP.

        Returns:
            bytes: Mensagem UADP binária
        """
        buffer = bytearray()
        count = len(self.dataset_messages)
        if count > 255:
            raise ValueError("no máximo 255 DataSetMessages por NetworkMessage")
        if count != 1 and not self.include_payload_header:
            raise ValueError("sem PayloadHeader só cabe uma DataSetMessage")

        pid_type = self._publisher_id_type()
        ext1 = pid_type
        if self.dataset_class_id is not None:
            if len(self.dataset_class_id) != 16:
                raise ValueError("DataSetClassId deve ter 16 bytes")
            ext1 |= UADPFlags.EXT1_DATASET_CLASS_ID

        # ===== 1. NetworkMessage Header =====
        flags = self.VERSION & UADPFlags.VERSION_MASK
        flags |= UADPFlags.PUBLISHER_ID_ENABLED
        if self.include_group_header:
            flags |= UADPFlags.GROUP_HEADER_ENABLED
        if self.include_payload_header:
            flags |= UADPFlags.PAYLOAD_HEADER_ENABLED
        if ext1:
            # Sem ExtendedFlags1 o PublisherId é Byte e não há DataSetClassId
            flags |= UADPFlags.EXTENDED_FLAGS1_ENABLED
        buffer.append(flags)
        if ext1:
            buffer.append(ext1)

        # PublisherId (tipo dado pelos bits 0-2 do ExtendedFlags1)
        pid = self.publisher_id
        if pid_type == UADPFlags.PUBLISHER_ID_STRING:
            buffer.extend(UADPEncoder.encode_string(pid))
        elif pid_type == UADPFlags.PUBLISHER_ID_BYTE:
            buffer.append(pid)
        elif pid_type == UADPFlags.PUBLISHER_ID_UINT16:
            buffer.extend(ustruct.pack('<H', pid))
        elif pid_type == UADPFlags.PUBLISHER_ID_UINT32:
            buffer.extend(ustruct.pack('<I', pid))
        else:
            buffer.extend(ustruct.pack('<Q', pid))

        # DataSetClassId
        if self.dataset_class_id is not None:
            buffer.extend(self.dataset_class_id)

        # ===== 2. Group Header (opcional) =====
        if self.include_group_header:
            buffer.append(UADPFlags.GROUP_WRITER_GROUP_ID
                          | UADPFlags.GROUP_GROUP_VERSION
                          | UADPFlags.GROUP_NETWORK_MESSAGE_NUMBER
                          | UADPFlags.GROUP_SEQUENCE_NUMBER)
            buffer.extend(ustruct.pack('<H', self.writer_group_id & 0xFFFF))
            buffer.extend(ustruct.pack('<I', self.group_version & 0xFFFFFFFF))
            buffer.extend(ustruct.pack('<H', self.network_message_number & 0xFFFF))
            buffer.extend(ustruct.pack('<H', self.sequence_number & 0xFFFF))

        # ===== 3. Payload Header =====
        if self.include_payload_header:
            buffer.append(count)
            for ds_msg in self.dataset_messages:
                buffer.extend(ustruct.pack('<H', ds_msg.dataset_writer_id))

        # ===== 4. Payload: DataSetMessages =====
        encoded = [ds.encode() for ds in self.dataset_messages]
        if self.include_payload_header and count > 1:
            for enc_msg in encoded:
                buffer.extend(ustruct.pack('<H', len(enc_msg)))
        for enc_msg in encoded:
            buffer.extend(enc_msg)

        return bytes(buffer)

    def encode_minimal(self):
        """
        Encoding mínimo válido: sem DataSetClassId nem GroupHeader e
        ExtendedFlags1 só se o tipo do PublisherId exigir.
        """
        saved = (self.dataset_class_id, self.include_group_header,
                 self.include_payload_header)
        self.dataset_class_id = None
        self.include_group_header = False
        self.include_payload_header = True
        try:
            return self.encode()
        finally:
            (self.dataset_class_id, self.include_group_header,
             self.include_payload_header) = saved

    @staticmethod
    def decode(data, raw_field_types=None, field_names=None):
        """
        Decodifica NetworkMessage UADP, incluindo DataSetMessages e campos.

        Args:
            data: bytes da mensagem
            raw_field_types: dict {DataSetWriterId: [type_id, ...]}, só
                             necessário para DataSetMessages em RawData
            field_names: dict {DataSetWriterId: [nome, ...]} (opcional)

        Returns:
            UADPNetworkMessage, ou None se inválido/não suportado
            (o motivo fica em UADPNetworkMessage.last_error)
        """
        UADPNetworkMessage.last_error = None
        try:
            return UADPNetworkMessage._decode(data, raw_field_types or {},
                                              field_names or {})
        except Exception as e:
            UADPNetworkMessage.last_error = "mensagem truncada ou inválida: %s" % e
            return None

    @staticmethod
    def _fail(reason):
        UADPNetworkMessage.last_error = reason
        return None

    @staticmethod
    def _decode(data, raw_field_types, field_names):
        if len(data) < 2:
            return UADPNetworkMessage._fail("mensagem curta demais")

        offset = 0
        msg = UADPNetworkMessage("", 0)

        flags = data[offset]
        offset += 1
        version = flags & UADPFlags.VERSION_MASK
        if version != 1:
            return UADPNetworkMessage._fail("versão UADP não suportada: %d" % version)

        ext1 = 0
        ext2 = 0
        if flags & UADPFlags.EXTENDED_FLAGS1_ENABLED:
            ext1 = data[offset]
            offset += 1
            if ext1 & UADPFlags.EXT1_EXTENDED_FLAGS2:
                ext2 = data[offset]
                offset += 1

        if ext2 & UADPFlags.EXT2_CHUNK:
            return UADPNetworkMessage._fail("NetworkMessage em chunks não suportada")
        if ext2 & UADPFlags.EXT2_PROMOTED_FIELDS:
            return UADPNetworkMessage._fail("PromotedFields não suportados")
        if ext2 & UADPFlags.EXT2_MESSAGE_TYPE_MASK:
            return UADPNetworkMessage._fail("só NetworkMessage de dados é suportada")
        if ext1 & UADPFlags.EXT1_SECURITY:
            return UADPNetworkMessage._fail("segurança (SecurityHeader) ainda não suportada")

        # PublisherId
        if flags & UADPFlags.PUBLISHER_ID_ENABLED:
            pid_type = ext1 & UADPFlags.PUBLISHER_ID_TYPE_MASK
            if pid_type == UADPFlags.PUBLISHER_ID_BYTE:
                msg.publisher_id, offset = UADPDecoder.decode_byte(data, offset)
            elif pid_type == UADPFlags.PUBLISHER_ID_UINT16:
                msg.publisher_id, offset = UADPDecoder.decode_uint16(data, offset)
            elif pid_type == UADPFlags.PUBLISHER_ID_UINT32:
                msg.publisher_id, offset = UADPDecoder.decode_uint32(data, offset)
            elif pid_type == UADPFlags.PUBLISHER_ID_UINT64:
                msg.publisher_id, offset = UADPDecoder.decode_uint64(data, offset)
            elif pid_type == UADPFlags.PUBLISHER_ID_STRING:
                msg.publisher_id, offset = UADPDecoder.decode_string(data, offset)
            else:
                return UADPNetworkMessage._fail("tipo de PublisherId reservado: %d" % pid_type)
        else:
            msg.publisher_id = None

        # DataSetClassId
        if ext1 & UADPFlags.EXT1_DATASET_CLASS_ID:
            msg.dataset_class_id = bytes(data[offset:offset + 16])
            if len(msg.dataset_class_id) != 16:
                raise ValueError("DataSetClassId truncado")
            offset += 16

        # Group Header
        if flags & UADPFlags.GROUP_HEADER_ENABLED:
            msg.include_group_header = True
            group_flags = data[offset]
            offset += 1
            if group_flags & UADPFlags.GROUP_WRITER_GROUP_ID:
                msg.writer_group_id, offset = UADPDecoder.decode_uint16(data, offset)
            if group_flags & UADPFlags.GROUP_GROUP_VERSION:
                msg.group_version, offset = UADPDecoder.decode_uint32(data, offset)
            if group_flags & UADPFlags.GROUP_NETWORK_MESSAGE_NUMBER:
                msg.network_message_number, offset = UADPDecoder.decode_uint16(data, offset)
            if group_flags & UADPFlags.GROUP_SEQUENCE_NUMBER:
                msg.sequence_number, offset = UADPDecoder.decode_uint16(data, offset)

        # Payload Header
        ds_count = 1
        writer_ids = []
        msg.include_payload_header = bool(flags & UADPFlags.PAYLOAD_HEADER_ENABLED)
        if msg.include_payload_header:
            ds_count = data[offset]
            offset += 1
            for _ in range(ds_count):
                wid, offset = UADPDecoder.decode_uint16(data, offset)
                writer_ids.append(wid)
        else:
            writer_ids.append(None)  # sem PayloadHeader: o WriterId não vem no fio

        # Timestamp / PicoSeconds do cabeçalho estendido
        if ext1 & UADPFlags.EXT1_TIMESTAMP:
            msg.timestamp, offset = UADPDecoder.decode_datetime(data, offset)
        if ext1 & UADPFlags.EXT1_PICOSECONDS:
            offset += 2

        # Sizes (só com PayloadHeader e mais de uma DataSetMessage)
        sizes = None
        if msg.include_payload_header and ds_count > 1:
            sizes = []
            for _ in range(ds_count):
                size, offset = UADPDecoder.decode_uint16(data, offset)
                sizes.append(size)

        msg._raw_payload = bytes(data[offset:])
        msg._writer_ids = writer_ids
        msg._ds_count = ds_count

        # Payload: DataSetMessages
        for i in range(ds_count):
            wid = writer_ids[i]
            end = offset + sizes[i] if sizes else len(data)
            if end > len(data):
                raise ValueError("tamanho da DataSetMessage passa do fim da mensagem")
            ds = UADPDataSetMessage.decode(
                data, offset, end, wid,
                raw_field_types=raw_field_types.get(wid),
                field_names=field_names.get(wid))
            msg.dataset_messages.append(ds)
            if sizes:
                offset = end

        return msg


# =============================================================================
# UADP Publisher
# =============================================================================

class UADPPublisher:
    """
    Publisher OPC UA PubSub com UADP encoding sobre MQTT.
    Interface similar ao OPCUAPublisher (JSON) para fácil migração.
    """
    
    def __init__(self, publisher_id, mqtt_client, base_topic="opcua/uadp",
                 dataset_class_id=None):
        """
        Args:
            publisher_id: Identificador do publisher (string ou int)
            mqtt_client: Instância MQTTClient configurada
            base_topic: Tópico MQTT base
            dataset_class_id: GUID de 16 bytes do DataSetClass (opcional).
                              Com ele e publisher_id string, a mensagem sai
                              no formato validado com o OpcCmd.
        """
        self.publisher_id = publisher_id
        self.mqtt = mqtt_client
        self.base_topic = base_topic
        self.dataset_class_id = dataset_class_id
        self.message_count = 0
        self.connected = False
        self.writer_group_id = 1
        
        # Estatísticas
        self.bytes_sent = 0
    
    def connect(self):
        """Conecta ao broker MQTT."""
        try:
            self.mqtt.connect()
            self.connected = True
            print(f"[UADPPublisher] Conectado ao broker MQTT")
            return True
        except Exception as e:
            print(f"[UADPPublisher] Erro ao conectar: {e}")
            self.connected = False
            return False
    
    def disconnect(self):
        """Desconecta do broker."""
        try:
            self.mqtt.disconnect()
            self.connected = False
            print("[UADPPublisher] Desconectado")
        except:
            pass
    
    def publish(self, dataset_writer_id, data_dict, topic_suffix=None):
        """
        Publica dados em formato UADP.
        
        Args:
            dataset_writer_id: ID do DataSetWriter
            data_dict: Dict {campo: valor} ou {campo: (valor, tipo)}
            topic_suffix: Sufixo opcional para tópico
        
        Returns:
            bool: True se publicou com sucesso
        """
        if not self.connected:
            print("[UADPPublisher] Não conectado!")
            return False
        
        try:
            self.message_count += 1
            
            # Cria NetworkMessage
            net_msg = UADPNetworkMessage(
                publisher_id=self.publisher_id,
                writer_group_id=self.writer_group_id,
                dataset_class_id=self.dataset_class_id
            )
            net_msg.sequence_number = self.message_count
            
            # Cria DataSetMessage
            ds_msg = UADPDataSetMessage(
                dataset_writer_id=dataset_writer_id,
                sequence_number=self.message_count
            )
            
            # Adiciona campos
            for field_name, value in data_dict.items():
                if isinstance(value, tuple):
                    # (valor, tipo) explícito
                    ds_msg.add_field(field_name, value[0], value[1])
                elif isinstance(value, UADPDataValue):
                    ds_msg.add_data_value(field_name, value)
                else:
                    # Infere tipo
                    ds_msg.add_field(field_name, value)
            
            net_msg.add_dataset_message(ds_msg)
            
            # Serializa
            payload = net_msg.encode()
            
            # Publica
            topic = self.base_topic
            if topic_suffix:
                topic = f"{self.base_topic}/{topic_suffix}"
            
            self.mqtt.publish(topic, payload)
            self.bytes_sent += len(payload)
            
            print(f"[UADPPublisher] Msg #{self.message_count}: {len(payload)} bytes em {topic}")
            return True
            
        except Exception as e:
            print(f"[UADPPublisher] Erro: {e}")
            return False
    
    def publish_minimal(self, dataset_writer_id, data_dict, topic_suffix=None):
        """
        Publica com encoding mínimo para máxima eficiência.
        """
        if not self.connected:
            return False
        
        try:
            self.message_count += 1
            
            net_msg = UADPNetworkMessage(self.publisher_id, self.writer_group_id)
            net_msg.sequence_number = self.message_count
            
            ds_msg = UADPDataSetMessage(dataset_writer_id, self.message_count)
            
            for field_name, value in data_dict.items():
                if isinstance(value, tuple):
                    ds_msg.add_field(field_name, value[0], value[1])
                else:
                    ds_msg.add_field(field_name, value)
            
            net_msg.add_dataset_message(ds_msg)
            
            # Usa encoding mínimo
            payload = net_msg.encode_minimal()
            
            topic = self.base_topic
            if topic_suffix:
                topic = f"{self.base_topic}/{topic_suffix}"
            
            self.mqtt.publish(topic, payload)
            self.bytes_sent += len(payload)
            
            return True
            
        except Exception as e:
            print(f"[UADPPublisher] Erro: {e}")
            return False
    
    def get_stats(self):
        """Retorna estatísticas."""
        return {
            "messages_sent": self.message_count,
            "bytes_sent": self.bytes_sent,
            "avg_msg_size": self.bytes_sent / max(self.message_count, 1)
        }


# =============================================================================
# UADP Subscriber
# =============================================================================

class UADPSubscriber:
    """
    Subscriber OPC UA PubSub para mensagens UADP.
    """
    
    def __init__(self, subscriber_id, mqtt_client):
        self.subscriber_id = subscriber_id
        self.mqtt = mqtt_client
        self.connected = False
        self.subscriptions = []
        
        # Callbacks
        self._on_message_callback = None
        self._on_raw_callback = None
        self._on_error_callback = None
        
        # Estatísticas
        self.stats = {
            "received": 0,
            "decoded": 0,
            "errors": 0,
            "bytes_received": 0
        }
    
    def connect(self):
        """Conecta ao broker."""
        try:
            self.mqtt.connect()
            self.mqtt.set_callback(self._mqtt_callback)
            self.connected = True
            print(f"[UADPSubscriber] Conectado")
            return True
        except Exception as e:
            print(f"[UADPSubscriber] Erro: {e}")
            return False
    
    def disconnect(self):
        """Desconecta."""
        try:
            self.mqtt.disconnect()
            self.connected = False
            print("[UADPSubscriber] Desconectado")
        except:
            pass
    
    def subscribe(self, topic="opcua/uadp/#"):
        """Inscreve em tópico."""
        if not self.connected:
            return False
        
        try:
            self.mqtt.subscribe(topic)
            self.subscriptions.append(topic)
            print(f"[UADPSubscriber] Inscrito em: {topic}")
            return True
        except Exception as e:
            print(f"[UADPSubscriber] Erro: {e}")
            return False
    
    def on_message(self, callback):
        """
        Define callback para mensagens decodificadas.
        callback(network_message: UADPNetworkMessage, topic: str)
        """
        self._on_message_callback = callback
    
    def on_raw(self, callback):
        """
        Define callback para dados brutos.
        callback(topic: str, payload: bytes)
        """
        self._on_raw_callback = callback
    
    def on_error(self, callback):
        """
        Define callback para erros.
        callback(error: str, payload: bytes)
        """
        self._on_error_callback = callback
    
    def _mqtt_callback(self, topic, payload):
        """Callback interno MQTT."""
        self.stats["received"] += 1
        self.stats["bytes_received"] += len(payload)
        
        if isinstance(topic, bytes):
            topic = topic.decode()
        
        # Callback raw
        if self._on_raw_callback:
            self._on_raw_callback(topic, payload)
        
        # Tenta decodificar
        try:
            net_msg = UADPNetworkMessage.decode(payload)
            
            if net_msg:
                self.stats["decoded"] += 1
                
                if self._on_message_callback:
                    self._on_message_callback(net_msg, topic)
            else:
                self.stats["errors"] += 1
                if self._on_error_callback:
                    reason = UADPNetworkMessage.last_error or "Falha ao decodificar"
                    self._on_error_callback(reason, payload)
                    
        except Exception as e:
            self.stats["errors"] += 1
            if self._on_error_callback:
                self._on_error_callback(str(e), payload)
    
    def check_messages(self):
        """Verifica mensagens pendentes (não-bloqueante)."""
        if not self.connected:
            return
        try:
            self.mqtt.check_msg()
        except:
            pass
    
    def wait_message(self):
        """Aguarda próxima mensagem (bloqueante)."""
        if not self.connected:
            return
        try:
            self.mqtt.wait_msg()
        except:
            pass
    
    def get_stats(self):
        """Retorna estatísticas."""
        return self.stats.copy()


# =============================================================================
# Funções Utilitárias
# =============================================================================

def compare_encoding_size(data_dict):
    """
    Compara tamanho entre JSON e UADP para mesmo payload.
    
    Args:
        data_dict: Dict {campo: valor}
    
    Returns:
        dict com tamanhos e economia
    """
    import ujson
    
    # Simula JSON (usando estrutura do opcua_pubsub.py)
    json_msg = {
        "MessageId": "1",
        "MessageType": "ua-data",
        "PublisherId": "ESP32",
        "Messages": [{
            "DataSetWriterId": 1000,
            "SequenceNumber": 1,
            "Payload": {}
        }]
    }
    
    for field, value in data_dict.items():
        json_msg["Messages"][0]["Payload"][field] = {
            "Value": value,
            "SourceTimestamp": "2026-01-11T00:00:00Z"
        }
    
    json_bytes = len(ujson.dumps(json_msg))
    
    # UADP
    net_msg = UADPNetworkMessage("ESP32", 1)
    ds_msg = UADPDataSetMessage(1000, 1)
    for field, value in data_dict.items():
        ds_msg.add_field(field, value)
    net_msg.add_dataset_message(ds_msg)
    
    uadp_bytes = len(net_msg.encode())
    uadp_minimal = len(net_msg.encode_minimal())
    
    savings_pct = (1 - uadp_bytes / json_bytes) * 100
    savings_minimal_pct = (1 - uadp_minimal / json_bytes) * 100
    
    return {
        "json_bytes": json_bytes,
        "uadp_bytes": uadp_bytes,
        "uadp_minimal_bytes": uadp_minimal,
        "savings_percent": round(savings_pct, 1),
        "savings_minimal_percent": round(savings_minimal_pct, 1),
        "ratio": round(json_bytes / uadp_bytes, 2)
    }


def benchmark_encoding(num_iterations=100, num_fields=5):
    """
    Benchmark de performance: JSON vs UADP.
    
    Returns:
        dict com tempos de serialização
    """
    import ujson
    
    # Dados de teste
    data = {f"Field_{i}": i * 10.5 for i in range(num_fields)}
    
    # Benchmark JSON
    json_times = []
    for i in range(num_iterations):
        t0 = time.ticks_us()
        
        json_msg = {
            "MessageId": str(i),
            "MessageType": "ua-data",
            "PublisherId": "ESP32",
            "Messages": [{
                "DataSetWriterId": 1000,
                "SequenceNumber": i,
                "Payload": {f: {"Value": v} for f, v in data.items()}
            }]
        }
        _ = ujson.dumps(json_msg)
        
        t1 = time.ticks_us()
        json_times.append(time.ticks_diff(t1, t0))
    
    # Benchmark UADP
    uadp_times = []
    for i in range(num_iterations):
        t0 = time.ticks_us()
        
        net_msg = UADPNetworkMessage("ESP32", 1)
        net_msg.sequence_number = i
        ds_msg = UADPDataSetMessage(1000, i)
        for f, v in data.items():
            ds_msg.add_field(f, v)
        net_msg.add_dataset_message(ds_msg)
        _ = net_msg.encode()
        
        t1 = time.ticks_us()
        uadp_times.append(time.ticks_diff(t1, t0))
    
    # Benchmark UADP Minimal
    uadp_min_times = []
    for i in range(num_iterations):
        t0 = time.ticks_us()
        
        net_msg = UADPNetworkMessage("ESP32", 1)
        net_msg.sequence_number = i
        ds_msg = UADPDataSetMessage(1000, i)
        for f, v in data.items():
            ds_msg.add_field(f, v)
        net_msg.add_dataset_message(ds_msg)
        _ = net_msg.encode_minimal()
        
        t1 = time.ticks_us()
        uadp_min_times.append(time.ticks_diff(t1, t0))
    
    def calc_stats(times):
        avg = sum(times) / len(times)
        min_t = min(times)
        max_t = max(times)
        return {"mean_us": avg, "min_us": min_t, "max_us": max_t}
    
    json_stats = calc_stats(json_times)
    uadp_stats = calc_stats(uadp_times)
    uadp_min_stats = calc_stats(uadp_min_times)
    
    speedup = json_stats["mean_us"] / uadp_stats["mean_us"]
    speedup_min = json_stats["mean_us"] / uadp_min_stats["mean_us"]
    
    return {
        "iterations": num_iterations,
        "fields": num_fields,
        "json": json_stats,
        "uadp": uadp_stats,
        "uadp_minimal": uadp_min_stats,
        "speedup": round(speedup, 2),
        "speedup_minimal": round(speedup_min, 2)
    }


# =============================================================================
# Exemplo de Uso
# =============================================================================

def example_usage():
    """Demonstra uso básico do UADP."""
    print("\n" + "="*50)
    print("OPC UA PubSub UADP - Exemplo")
    print("="*50)
    
    # 1. Comparar tamanhos
    print("\n[1] Comparação de tamanho JSON vs UADP:")
    data = {
        "Temperature": 25.5,
        "Humidity": 60,
        "Pressure": 1013.25,
        "Status": True,
        "Counter": 12345
    }
    
    comparison = compare_encoding_size(data)
    print(f"    JSON:         {comparison['json_bytes']} bytes")
    print(f"    UADP:         {comparison['uadp_bytes']} bytes ({comparison['savings_percent']}% menor)")
    print(f"    UADP Minimal: {comparison['uadp_minimal_bytes']} bytes ({comparison['savings_minimal_percent']}% menor)")
    print(f"    Ratio:        {comparison['ratio']}x")
    
    # 2. Benchmark de serialização
    print("\n[2] Benchmark de serialização (100 iterações, 5 campos):")
    bench = benchmark_encoding(100, 5)
    print(f"    JSON:         {bench['json']['mean_us']:.1f} µs")
    print(f"    UADP:         {bench['uadp']['mean_us']:.1f} µs ({bench['speedup']}x mais rápido)")
    print(f"    UADP Minimal: {bench['uadp_minimal']['mean_us']:.1f} µs ({bench['speedup_minimal']}x mais rápido)")
    
    # 3. Criar mensagem UADP
    print("\n[3] Criando mensagem UADP:")
    net_msg = UADPNetworkMessage("ESP32-UADP-001", writer_group_id=100)
    
    ds_msg = UADPDataSetMessage(dataset_writer_id=1000, sequence_number=1)
    ds_msg.add_field("Temperature", 25.5, OPCUATypes.FLOAT)
    ds_msg.add_field("Humidity", 60, OPCUATypes.INT32)
    ds_msg.add_field("Status", True, OPCUATypes.BOOLEAN)
    
    net_msg.add_dataset_message(ds_msg)
    
    payload = net_msg.encode()
    print(f"    Payload: {len(payload)} bytes")
    print(f"    Hex: {payload.hex()}")
    
    # 4. Decodificar mensagem
    print("\n[4] Decodificando mensagem:")
    decoded = UADPNetworkMessage.decode(payload)
    if decoded:
        print(f"    PublisherId: {decoded.publisher_id}")
        print(f"    WriterGroupId: {decoded.writer_group_id}")
        print(f"    DataSetMessages: {decoded._ds_count}")
        for ds in decoded.dataset_messages:
            print(f"    Writer {ds.dataset_writer_id}: {ds.get_values()}")
    
    print("\n[OK] Módulo UADP funcionando!")
    return True


# Executa exemplo ao importar (pode comentar em produção)
if __name__ == "__main__":
    example_usage()