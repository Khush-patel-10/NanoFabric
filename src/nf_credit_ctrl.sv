// One credit pool per output. Reset assumes an empty downstream endpoint.
module nf_credit_ctrl #(
    parameter int unsigned CREDIT_DEPTH = 2
) (
    input  logic clk,
    input  logic rst_n,
    input  logic tx_req,
    input  logic credit_return,
    output logic credit_available,
    output logic tx_accept
);
    if (CREDIT_DEPTH != 1 && CREDIT_DEPTH != 2 && CREDIT_DEPTH != 3 &&
        CREDIT_DEPTH != 4 && CREDIT_DEPTH != 8) begin : g_invalid
        initial $fatal(1, "Unsupported CREDIT_DEPTH");
    end

    localparam int COUNT_W = $clog2(CREDIT_DEPTH + 1);
    localparam logic [COUNT_W-1:0] CAPACITY = COUNT_W'(CREDIT_DEPTH);
    logic [COUNT_W-1:0] credit_count;

    // Only capacity already registered at the start of the cycle can be spent.
    assign credit_available = rst_n && (credit_count != 0);
    assign tx_accept = tx_req && credit_available;

    always_ff @(posedge clk) begin
        if (!rst_n)
            credit_count <= CAPACITY;
        else if (tx_accept && !credit_return)
            credit_count <= credit_count - 1'b1;
        else if (credit_return && !tx_accept && credit_count != CAPACITY)
            credit_count <= credit_count + 1'b1;
        // Simultaneous acceptance and return cancel, including at capacity.
    end
endmodule
