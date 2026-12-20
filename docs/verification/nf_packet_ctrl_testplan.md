# Standalone packet-controller tests

Run `make packet`. The driver directly emulates a FIFO head and downstream readiness. Each cycle the scoreboard compares the settled pre-edge interface against a Python list of accepted flits. It reconstructs complete output packets and checks their boundaries. Reset discards incomplete packets. No internal RTL signals are sampled.

- Send all 16 headers with no gaps, then repeat with four invalid cycles and three blocked cycles before each transfer. Flip the payload MSB relative to the header destination.
- Reset after a stalled payload with each possible outstanding count, then send an immediate header-only packet.
- Generate 200 packets per seed for seeds 0–9 with randomized lengths, destinations, payload values, starvation and backpressure.
- Require all 31 functional bins. These cover 16 completed destination/length combinations, three phases crossed with four events, consecutive completions, immediate next headers and opposite payload MSBs.
- Check simulation XML, Verilator line, branch and toggle counters, lint, and latch-free generic synthesis. Separate expression coverage is unavailable in this setup. No PDK mapping or integrated router behavior is tested.
