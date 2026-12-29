// First set bit at or above cursor, wrapping once.
module nf_v2_rr #(parameter int N = 2) (
    input logic [N-1:0] requests,
    input logic [N-1:0] urgent, congested, spare,
    input logic [$clog2(N)-1:0] cursor,
    output logic [N-1:0] winner
);
    // Filter within this grant's candidate set before applying circular order.
    wire [N-1:0] high = requests & urgent;
    wire [N-1:0] full = requests & congested;
    wire [N-1:0] room = requests & spare;
    wire [N-1:0] ranked = (|high) ? high : (|full) ? full : (|room) ? room : requests;
    logic [N-1:0] upper, candidates;
    assign upper = ranked & ({N{1'b1}} << cursor);
    assign candidates = |upper ? upper : ranked;
    assign winner = candidates & (~candidates + 1'b1);
endmodule
