# Surrogate2 Technical Specification

## Overview

Surrogate2 is a production-ready bidirectional missile datalink emulation system for USRP SDRs.

## RF Parameters

| Parameter | Range | Default |
|-----------|-------|---------|
| Device | b205, b210 | b210 |
| Sample Rate | 1e6 - 30e6 | 1e6 |
| Gain | 0 - 60 dB | 30 dB |
| Frequency | 70 MHz - 6 GHz | 2.4 GHz |

## Frequency Hopping

### Hop Types

- **fixed**: Single frequency, no hopping
- **fast_hop**: Dwell time < symbol time, frequency changes per burst
- **slow_hop**: Dwell time > symbol time
- **sequential**: Sequential through frequency list
- **pseudo_random**: Random access pattern
- **custom**: User-defined pattern

### Timing

| Parameter | Description |
|-----------|------------|
| dwell_time | Time on each frequency |
| transition_time | Hop transition time |
| jitter | Timing jitter ± |

## Modulation

### Chip Modulation

| Type | Bits/Symbol | Description |
|------|------------|-------------|
| bpsk | 1 | Binary Phase Shift Keying |
| qpsk | 2 | Quadrature PSK |
| ccsk | 4 | Cyclic Code Shift Keying |
| ook | 1 | On-Off Keying |

### Spreading Codes

| Type | Lengths | Description |
|------|---------|-------------|
| gold | 1023, 2047, 4095 | Gold codes (preferred) |
| walsh | 64, 256 | Walsh-Hadamard |
| pn | Any | Pseudo-noise |

## Frame Structure

```
+------------------+------------+------------------+----------+-------+
|   Preamble      |  Syncword  |     Header      |   Data   |  CRC  |
|   (8 bits)     |  (16 bits) |   (80 bits)    | (varies) | (16)  |
+------------------+------------+------------------+----------+-------+
      INVARIANT        INVARIANT       VARIANT
```

- **Preamble**: Alternating 10101010 pattern for AGC
- **Syncword**: 0xEC98 (invariant for frame detection)
- **Header**: Frame type, length, sequence, timestamp, flags
- **Data**: Up to 256 bytes
- **CRC**: CRC-16-CCITT

## Timing Parameters

| Parameter | Description |
|-----------|------------|
| pps_source | External, internal, or GPSDO |
| update_period | Burst update period |
| first_duration | First burst duration after PPS |
| jitter | Timing jitter |

## Anomaly Types

| Type | Parameters | Description |
|------|------------|-------------|
| bit_flip | probability | Random bit errors |
| frame_drop | probability | Drop frames |
| frame_duplicate | probability | Duplicate frames |
| freq_offset | offset_hz | Frequency offset |

## Control Protocol

### Command Format

```json
{
  "cmd": "command_name",
  "param1": "value1",
  "param2": "value2"
}
```

### Responses

```json
{
  "success": true,
  "data": {...},
  "error": ""
}
```

## Performance

| Metric | Target |
|--------|--------|
| Bit Rate | 50 kbps |
| Frame Size | Up to 256 bytes |
| Hop Rate | Up to 1000 hops/sec |
| Latency | < 10 ms |

## APIs

### Python API

```python
from surrogate import Surrogate, create_surrogate

surrogate = create_surrogate("config/default.yaml")
surrogate.configure()
surrogate.start()
```

### CLI

```bash
python -m surrogate.surrogate -c config.yaml
```