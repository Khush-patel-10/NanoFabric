# FIFO unit verification

Each configuration runs one Cocotb regression. The driver changes data and handshake inputs with the clock low. After 5 ns of settling, the scoreboard compares pre-edge outputs to an independent deque and advances that model. The clock then rises for 5 ns. Invalid data is ignored. Every drain includes extra ready cycles to detect spurious outputs.

| Directed checks | Cases |
|---|---|
| FIFO-001–007 | Reset, enqueue, drain, capacity, overflow, underflow and ordering |
| FIFO-008–010 | Simultaneous requests from every occupancy, full replacement and empty no-bypass |
| FIFO-011–014 | Repeated wraps, sustained transfers and output stalls |
| FIFO-015–017 | Reset at every occupancy with valid and ready asserted |
| FIFO-018–022 | Saturation, single-slot replacement, data patterns, held producer and idle |

The full matrix crosses widths 1, 4 and 8 with depths 1, 2, 4 and 8. Seeds 0–9 each run 5,000 cycles. Seed 100 adds 100,000 cycles. Profiles include balanced, producer-heavy, consumer-heavy, saturation, congestion and 32-cycle bursts. Seeds 6–9 and 100 inject resets. On failure, inspect the last seed marker and scoreboard history in `build/w<W>d<D>/regression.log`. Reproduce from the root with `bash scripts/fifo.sh W D regression` using numeric W and D.

## Coverage and pass criteria

Each configuration requires all planned bins and no scoreboard errors. The scoreboard checks accepted minus received minus reset-flushed equals occupancy and requires an empty final drain.

- Request bins cross pre-edge occupancy with valid and ready. Operation bins cross occupancy with accepted push and pop. Only legal combinations are goals.
- Reset bins cover every pre-reset occupancy. Stalls cross nonempty occupancy with durations 1, 2–3, 4–7 and 8+ cycles.
- Accepted data bins cover zero, all ones, alternating patterns and other values where possible.
- Wrap opportunities are inferred from accepted transfer counts since reset. Depth one has no moving address. Ordering checks verify behavior across wraps without reading internal RTL state.
- Verilator counters are reported per elaboration, using at least one hit per point. The only allowed zero-hit counters are constant depth-one address toggles. No separate expression metric is emitted by this Verilator setup.
- Lint and generic synthesis must pass with no inferred latches. Physical area, mutation testing and router integration are outside this phase.
