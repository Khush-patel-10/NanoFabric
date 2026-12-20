module nf_fifo #(
    parameter int unsigned DATA_WIDTH = 4,
    parameter int unsigned DEPTH = 2
) (
    input  logic                  clk,
    input  logic                  rst_n,
    input  logic [DATA_WIDTH-1:0] in_data,
    input  logic                  in_valid,
    output logic                  in_ready,
    output logic [DATA_WIDTH-1:0] out_data,
    output logic                  out_valid,
    input  logic                  out_ready
);
    if (DATA_WIDTH == 0 || (DEPTH != 1 && DEPTH != 2 && DEPTH != 4 && DEPTH != 8)) begin : g_invalid
        initial $fatal(1, "Expected positive DATA_WIDTH and DEPTH in {1,2,4,8}");
    end

    localparam int PTR_W = DEPTH > 1 ? $clog2(DEPTH) : 1;
    localparam int CNT_W = $clog2(DEPTH + 1);
    logic [DATA_WIDTH-1:0] mem [0:DEPTH-1];
    logic [PTR_W-1:0] rd_ptr, wr_ptr;
    logic [CNT_W-1:0] count;
    logic push, pop;

    assign out_valid = rst_n && (count != 0);
    assign out_data  = mem[rd_ptr];
    assign pop       = out_valid && out_ready;
    assign in_ready  = rst_n && ((count != CNT_W'(DEPTH)) || pop);
    assign push      = in_valid && in_ready;

    // Sample the old head before a same-address replacement takes effect.
    always_ff @(posedge clk) begin
        if (push) mem[wr_ptr] <= in_data;
    end

    always_ff @(posedge clk) begin
        if (!rst_n) count <= '0;
        else if (push && !pop) count <= count + 1'b1;
        else if (pop && !push) count <= count - 1'b1;
    end

    if (DEPTH == 1) begin : g_single
        assign rd_ptr = '0;
        assign wr_ptr = '0;
    end else begin : g_ring
        // Supported depths are powers of two, so truncation wraps naturally.
        always_ff @(posedge clk) begin
            if (!rst_n) begin
                rd_ptr <= '0;
                wr_ptr <= '0;
            end else begin
                if (push) wr_ptr <= wr_ptr + 1'b1;
                if (pop)  rd_ptr <= rd_ptr + 1'b1;
            end
        end
    end
endmodule
