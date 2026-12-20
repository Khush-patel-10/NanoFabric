# NanoFabric router and Tiny Tapeout interface

Two four-bit sources share two independent destinations. Source i enters a depth-two FIFO. Packet length excludes the header. The header MSB selects the destination and the low three bits give the number of following payloads. Header-only packets complete on acceptance. A non-final header reserves its destination through stalls and source gaps. Completed packets give contention preference to the other source. Initial priority favors source zero.

The valid heads are partitioned by destination. Grants within each output are one-hot-or-zero and an input cannot request both outputs. Grant selects data. For each output, a grant with a registered credit generates out_valid, the committed transmission event. Sample the nibble only on this event. It may otherwise show provisional data. That event spends one token and enables exactly the granted controller and FIFO. Completion feeds only registered arbitration state. The synthesis check requires zero combinational loops.

| Pins | Direction relative to design | Meaning |
|---|---|---|
| ui_in[3:0], ui_in[7:4] | in | Source 0, 1 data |
| uo_out[3:0], uo_out[7:4] | out | Destination 0, 1 data |
| uio[1:0] | in | Input valid bits |
| uio[3:2] | in | Output credit returns |
| uio[5:4] | out | Input ready bits |
| uio[7:6] | out | Committed output flit indicators |

Lower bit in each pair is port 0. uio_oe is 0xf0. Unused output drivers are tied low. The design assumes the Tiny Tapeout harness handles selection. ena is unused internally. Hold source data and valid until ready is sampled on a rising edge. Reset both endpoints and the router together with rst_n low through a rising edge. Clear outstanding returns and restore two free slots per destination. Transfers are suppressed during reset. Return one credit per slot freed using synchronous pulses or consecutive asserted cycles. A return at zero capacity enables transmission on the following cycle.
