# nf_fifo

The FIFO stores opaque flits in arrival order. DATA_WIDTH defaults to 4 and must be positive. DEPTH defaults to 2 and supports 1, 2, 4 and 8. Invalid configurations have a time-zero fatal check.

| Port | Direction | Meaning |
|---|---|---|
| clk | in | Rising edge samples transfers |
| rst_n | in | Low suppresses both handshake outputs immediately and clears state on the rising edge |
| in_data[DATA_WIDTH-1:0] | in | Producer flit |
| in_valid | in | Producer offers a flit |
| in_ready | out | An offered flit will be accepted |
| out_data[DATA_WIDTH-1:0] | out | Oldest flit when valid, otherwise unspecified |
| out_valid | out | Stored head is available |
| out_ready | in | Consumer accepts a valid flit |

Hold reset low through a rising edge before use. Storage has no reset. The producer holds valid and data until acceptance or reset. The FIFO holds a stalled output stable until transfer or reset.

## Edge semantics

A push or pop requires both valid and ready on its interface. A push alone increases occupancy, a pop alone decreases it, and simultaneous transfers leave it unchanged. No empty bypass is present. A push into an empty FIFO can first be consumed on the next rising edge.

At capacity a pop makes space on that same edge. The consumer samples the old head before the producer replaces the slot. At depth one both addresses are fixed at zero. Other depths use natural binary wrap. The combinational path from out_ready to in_ready must remain loop-free during router integration.

| Queue before | Offered | Consumer ready | Accepted output | Queue after |
|---|---|---|---|---|
| empty | A | yes | none | A |
| A | B | no | none | A B |
| A B | C | no | none | A B |
| A B | C | yes | A | B C |
| B C | none | yes | B | C |

The default FIFO uses eight data bits and four control bits. Generic synthesis uses Yosys `synth -nordff` to avoid duplicating the registered read address during memory mapping. Cell counts do not establish physical area or timing.
