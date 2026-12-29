// Same replacement contract as nf_fifo, with explicit wrap for depth three.
module nf_v2_fifo #(
    parameter int WIDTH = 3, DEPTH = 1
) (
    input logic clk, rst_n,
    input logic [WIDTH-1:0] data,
    input logic offer, pop,
    output logic ready, valid, full,
    output logic [WIDTH-1:0] head
);
    localparam int PW = DEPTH > 1 ? $clog2(DEPTH) : 1;
    localparam int CW = $clog2(DEPTH + 1);
    logic [CW-1:0] count;
    logic [PW-1:0] rd, wr;
    logic [WIDTH-1:0] mem [0:DEPTH-1];
    wire take = pop && valid;
    wire push = offer && ready;
    assign valid = rst_n && |count;
    assign full = count == CW'(DEPTH);
    assign ready = rst_n && (!full || take);
    assign head = mem[rd];

    always_ff @(posedge clk) begin
        if (push) mem[wr] <= data;
        if (!rst_n) count <= '0;
        else if (push && !take) count <= count + 1'b1;
        else if (take && !push) count <= count - 1'b1;
    end

    if (DEPTH == 1) begin : single
        assign rd = '0;
        assign wr = '0;
    end else begin : ring
        always_ff @(posedge clk) begin
            if (!rst_n) begin
                rd <= '0;
                wr <= '0;
            end else begin
                if (push) wr <= wr == PW'(DEPTH-1) ? '0 : wr + 1'b1;
                if (take) rd <= rd == PW'(DEPTH-1) ? '0 : rd + 1'b1;
            end
        end
    end
endmodule
