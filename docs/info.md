## How it works

NanoFabric V2 routes packets between two inputs and two outputs. Each input has two virtual channels (VCs), each holding one flit. Each output VC starts with two credits. A packet keeps ownership of its destination VC until its last flit transfers. The scheduler supports round-robin, weighted round-robin, strict VC1 priority and adaptive arbitration with aging.

| Pins | Signal |
|---|---|
| UI[3:0], UI[7:4] | Input 0, input 1. Each symbol has VC in bit 3 and flit in bits 2:0 |
| UO[3:0], UO[7:4] | Output 0, output 1 with the same encoding |
| UIO[1:0], UIO[3:2] | Lane 0, lane 1 operations driven by the host |
| UIO[4], UIO[5] | Input 0, input 1 accepted |
| UIO[6], UIO[7] | Output 0, output 1 transmitted |

The first flit encodes the output in bit 2 and payload length (0–3) in bits 1:0. Operation 01 offers data. Operations 10 and 11 also return one credit for the corresponding output's VC0 or VC1. Operation 00 uses the low two symbol bits as a return mask, with both high bits zero. A return applies even when an offer stalls. Retry the flit without repeating the credit.

## How to test

Select the project, hold inputs at zero and assert reset low for two rising clock edges. Reset the host queues and credit bookkeeping together. Drive before each rising edge and sample settled responses at the edge. Start with a slow clock. The implementation target is 20 ns.

With reset released, drive UI = 40 hex and UIO[3:0] = 5 for one edge. Both header-only packets should be accepted (UIO[7:4] = 3). On the next edge drive all zeros and expect UO = 40 hex and UIO[7:4] = C hex. After consuming both outputs, return the two VC0 credits with UI = 11 hex and UIO[3:0] = 0.

With both lane operations zero and UI[7:6] nonzero, the entire edge is for management. Defer traffic and returns. The [GPIO specification](v2/link.md) gives the policy and counter commands.

## External hardware

A clocked FPGA or microcontroller can drive the endpoint protocol. Provide two receive slots per output VC and return one credit per slot freed.
