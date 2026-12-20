# Packet controller

One controller consumes the 4-bit head of each input FIFO. Connect the FIFO output to in_flit and in_valid, and feed in_ready back to the FIFO. The controller passes the flit unchanged to out_flit. A future downstream grant with capacity drives out_ready. Route requests must be qualified with out_valid and independent of out_ready to avoid combinational loops.

State consists of a three-bit payload count and a saved destination bit. The active-low reset suppresses out_valid, in_ready and packet_done immediately. Hold it through a rising edge to clear both registers.

| State before edge | Accepted flit | Next state | packet_done |
|---|---|---|---|
| Header | Length zero | Header | 1 |
| Header | Length N from 1 to 7 | N remaining | 0 |
| More than one remaining | Payload | One fewer remaining | 0 |
| One remaining | Payload | Header | 1 |

Acceptance requires out_valid and out_ready at the rising edge. Without acceptance, state holds and packet_done is zero except that reset takes priority over state retention. Consecutive completions can keep packet_done high across successive edges. Sample it at each transfer.

is_header describes the expected flit even during starvation. In header mode dest comes from bit 3 and is meaningful only with a valid head. For payload it stays fixed through stalls and gaps. The producer must hold a stalled valid flit stable. A downstream owner must retain its lock across gaps until completion or reset. No ownership, arbitration or credit storage is implemented here.
