# NanoFabric 2×2 combinational crossbar

One crossbar serves two output ports. The positive DATA_WIDTH parameter defaults to 4. The verified widths are 1, 4 and 8. There are no clocks, resets or stored values.

| Port | Direction | Purpose |
|---|---|---|
| in0_flit, in1_flit | Input, DATA_WIDTH each | Opaque input data A and B |
| out0_sel, out1_sel | Input, 2 bits each | Corresponding output arbiter's grant vector, bit i selects source i |
| out0_flit, out1_flit | Output, DATA_WIDTH each | Independent selected data |

For each destination, replicate each selector bit to DATA_WIDTH, AND it with the respective source, then OR the two terms. An idle selection yields zero. A selected zero-valued flit is indistinguishable from idle on data pins alone. Selection describes a provisional path. Neither output carries transfer acceptance or validity. The module has no FIFO pop, arbitration, packet or credit logic.

## Complete binary selection contract

Each entry gives (output 0, output 1). Z denotes all zeros, M is A bitwise OR B. D marks duplicate-source violations. Every entry containing M is a multi-hot violation, including any overlapping source selection.

| out0_sel ↓ / out1_sel → | 00 | 01 | 10 | 11 |
|---|---|---|---|---|
| 00 | Z, Z | Z, A | Z, B | Z, M |
| 01 | A, Z | A, A (D) | A, B | A, M |
| 10 | B, Z | B, A | B, B (D) | B, M |
| 11 | M, Z | M, A | M, B | M, M |

Seven legal routes cover idle, four single paths, straight (01,10) and crossed (10,01). The remaining nine encodings have deterministic data behavior but are **illegal at router integration**. Each grant must be one-hot-or-zero, and the two grant masks must be disjoint. The unicast router must prevent a given input from being consumed by both outputs, even if both are ready. No hardware here detects or repairs these violations.

Each output depends only on its own selection and the corresponding bits of A and B. The contract applies after combinational settling. The module provides no stalled-data retention. External control must qualify transfers and uphold handshake stability. Binary tests do not characterize X/Z propagation or physical glitches.
