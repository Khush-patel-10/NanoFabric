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
    wire take = pop && valid;
    wire push = offer && ready;
    assign valid = rst_n && |count;
    assign full = count == CW'(DEPTH);
    assign ready = rst_n && (!full || take);

    if (DEPTH == 1) begin : slot
        // Any offer leaves the slot full, including an offer held off
        // behind an unconsumed head. Only an accepted push writes data.
        always_ff @(posedge clk)
            count <= rst_n && (offer || (count[0] && !pop));
    end else begin : occupancy
        always_ff @(posedge clk) begin
            if (!rst_n) count <= '0;
            else if (push && !take) count <= count + 1'b1;
            else if (take && !push) count <= count - 1'b1;
        end
    end

    if (DEPTH == 1) begin : single
        always_ff @(posedge clk)
            if (push) head <= data;
    end else if (DEPTH == 2) begin : pair
        // Keep the oldest flit at the output. On replacement at occupancy
        // one the incoming flit becomes head. At two, advance the older tail.
        logic [WIDTH-1:0] tail;
        always_ff @(posedge clk) begin
            if (push) tail <= data;
            if (take && full) head <= tail;
            else if (push && (!valid || take)) head <= data;
        end
    end else begin : ring
        logic [PW-1:0] rd, wr;
        logic [WIDTH-1:0] mem [0:DEPTH-1];
        assign head = mem[rd];
        always_ff @(posedge clk) begin
            if (push) mem[wr] <= data;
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
