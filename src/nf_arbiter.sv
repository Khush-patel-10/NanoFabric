// One instance per output. Only a granted, accepted flit changes state.
module nf_arbiter (
    input  logic       clk,
    input  logic       rst_n,
    input  logic [1:0] req,
    input  logic [1:0] is_header,
    input  logic [1:0] packet_done,
    input  logic       out_ready,
    output logic [1:0] grant
);
    logic locked, owner, rr_priority;
    logic transfer, completion, header_transfer;

    // An absent owner leaves the output idle. Readiness and completion
    // must never feed the combinational selection path.
    assign grant[0] = rst_n && req[0] &&
                      (locked ? !owner : (!req[1] || !rr_priority));
    assign grant[1] = rst_n && req[1] &&
                      (locked ? owner : (!req[0] || rr_priority));

    assign transfer = out_ready && (|grant);
    assign completion = transfer && (|(grant & packet_done));
    assign header_transfer = transfer && (|(grant & is_header));

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            locked      <= 1'b0;
            owner       <= 1'b0;
            rr_priority <= 1'b0;
        end else if (completion) begin
            locked      <= 1'b0;
            rr_priority <= grant[0];
        end else if (!locked && header_transfer) begin
            locked <= 1'b1;
            owner  <= grant[1];
        end
    end
endmodule
