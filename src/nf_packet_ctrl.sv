// One controller per input FIFO. out_ready includes grant and downstream capacity.
module nf_packet_ctrl (
    input  logic       clk,
    input  logic       rst_n,
    input  logic [3:0] in_flit,
    input  logic       in_valid,
    output logic       in_ready,
    output logic [3:0] out_flit,
    output logic       out_valid,
    input  logic       out_ready,
    output logic       dest,
    output logic       is_header,
    output logic       packet_done
);
    logic [2:0] remaining;
    logic saved_dest;
    logic transfer;

    assign out_flit  = in_flit;
    assign out_valid = rst_n && in_valid;
    assign in_ready  = rst_n && out_ready;
    assign transfer  = out_valid && out_ready;

    // Keep the route available through gaps between payload flits.
    assign is_header = (remaining == 0);
    assign dest = is_header ? in_flit[3] : saved_dest;
    assign packet_done = transfer && (is_header ? (in_flit[2:0] == 0)
                                                : (remaining == 1));

    always_ff @(posedge clk) begin
        if (!rst_n) begin
            remaining  <= '0;
            saved_dest <= 1'b0;
        end else if (transfer) begin
            if (is_header) begin
                saved_dest <= in_flit[3];
                remaining  <= in_flit[2:0];
            end else begin
                remaining <= remaining - 1'b1;
            end
        end
    end
endmodule
