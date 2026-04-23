# Surrogate2 - Bidirectional Missile Datalink Emulator

A production-ready configurable datalink surrogate system that emulates bidirectional missile data links using USRP B205/B210 SDRs and GNU Radio.

## Features

- **Bidirectional Data Link** - Half-duplex (TDD), full-duplex (2 SDRs), or dual-station operation
- **Frequency Hopping** - Fast hop, slow hop, sequential, pseudo-random patterns with configurable dwell/transition times
- **DSSS Spreading** - Gold codes, Walsh/Hadamard, or PN sequences
- **Modulation** - BPSK, QPSK, CCSK, OOK support
- **Burst Transmission** - Timed gate with configurable update periods and timing jitter
- **Frame Structure** - Preamble + syncword (invariant) + header + data + CRC
- **Anomaly Injection** - Bit flips, frame drops, duplicates, frequency offsets for testing
- **Real-time Control** - ZeroMQ + HTTP APIs for dynamic parameter changes
- **Configurable Logging** - Timing, transmission, and error logging with file rotation

## Hardware Requirements

- USRP B205 or B210 SDR
- Ubuntu 22.04/24.04 or similar Linux distribution
- Python 3.11+

## Installation

```bash
# Clone the repository
git clone https://github.com/mtmann213/surrogate2.git
cd surrogate2

# Install dependencies
pip install -r requirements.txt

# Or install in development mode
pip install -e .
```

## Quick Start

```bash
# Run with default configuration
python -m surrogate.surrogate

# Or specify a config file
python -m surrogate.surrogate -c config/my_config.yaml

# Validate configuration
python -m surrogate.surrogate -c config/default.yaml --validate
```

## Configuration

All parameters are configured via YAML. See `config/default.yaml` for the full configuration schema.

### Key Configuration Sections

```yaml
# RF Parameters
rf:
  device: "b210"
  sample_rate: 1e6
  gain: 30

# Frequency Hopping
frequency:
  center: 2.4e9
  hopping:
    enable: true
    type: "fast_hop"
    frequencies: [2.4e9, 2.42e9, 2.44e9, 2.46e9, 2.48e9]
    dwell_time: 0.001

# Modulation & Spreading
modulation:
  chip_rate: 1e6
  chip_modulation: "bpsk"
  spreading:
    code_type: "gold"
    code_length: 1023

# Data Link
data:
  bit_rate: 50000
  crc: "crc16"

# Anomaly Injection
anomaly:
  enable: false
  types:
    bit_flip:
      enable: false
      probability: 0.001

# Control API
control:
  enable: true
  zmq_endpoint: "tcp://*:5557"
  http_endpoint: "localhost:8080"
```

## Control API

### ZeroMQ Commands

Send JSON commands to `tcp://*:5557`:

```json
{"cmd": "set_freq", "value": 2.45e9}
{"cmd": "set_hop_pattern", "frequencies": [2.4e9, 2.42e9]}
{"cmd": "set_gain", "value": 30}
{"cmd": "inject_anomaly", "type": "bit_flip", "enable": true}
{"cmd": "get_status"}
{"cmd": "reload_config"}
```

### HTTP Endpoints

- `GET /status` - Get system status
- `POST /` - Send command

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│              CONTROL PLANE (Python)                        │
│  ┌────────────┐  ┌────────────┐  ┌──────────────────┐   │
│  │  Config   │  │  ZeroMQ   │  │  Anomaly        │   │
│  │  File    │  │  API      │  │  Controller     │   │
│  └────────────┘  └────────────┘  └─────���────────────────┘   │
└───────────────────────────────────────────────────────┘
                        │
┌───────────────────────────────────────────────────────┐
│              DATA PLANE (GNU Radio + Python)               │
│                                                      │
│  TX:  Source → Frame → Spread → Modulate → Hop → RF   │
│  RX:  RF → Detect → Sync → Demod → Despread → Parse   │
│                                                      │
│  DUPLEX: Half-duplex / Full-duplex / Dual-station      │
└───────────────────────────────────────────────────────┘
```

## Module Structure

| Module | Description |
|--------|-------------|
| `surrogate.config` | Configuration types, schema, loader |
| `surrogate.core` | USRP interface, duplex controller, time sync |
| `surrogate.tx` | Data source, frame generator, DSSS spread, modulation, hopping |
| `surrogate.rx` | Signal detection, sync, despreading, demodulation, parsing |
| `surrogate.anomaly` | Fault injection (bit flips, frame drops, etc.) |
| `surrogate.control` | ZeroMQ and HTTP control API |
| `surrogate.log` | Logging handlers |

## Testing

```bash
# Run unit tests
python -m pytest tests/ -v

# Run specific test file
python -m pytest tests/test_frame.py -v

# Run with coverage
python -m pytest tests/ --cov=surrogate
```

## Development

### Running in Simulation Mode

The system runs without actual hardware:

```bash
python -m surrogate.surrogate --config config/default.yaml
```

### Adding New Modulation Types

1. Add to `ChipModulation` enum in `config/types.py`
2. Implement in `tx/modulate.py` and `rx/demodulate.py`

### Adding New Anomaly Types

1. Add to `AnomalyType` enum in `anomaly/types.py`
2. Implement in `anomaly/injector.py`

## License

MIT License

## Author

mtmann213

## Repository

https://github.com/mtmann213/surrogate2