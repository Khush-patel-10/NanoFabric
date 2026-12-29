// Atomic policy image. Only a complete, consecutive sequence can commit.
// The wrapper asserts pause for every management edge, including invalid ones.
module nf_v2_config #(
    parameter int WEIGHT_BITS = 8, AGE_WIDTH = 3,
    parameter bit ENABLE_WRR = 1, ENABLE_QOS = 1,
                  ENABLE_AGING = 1, ENABLE_ADAPTIVE = 1
) (
    input wire clk, rst_n, pause,
    input wire [7:0] command,
    output logic [7:0] read_data,
    output logic [1:0] mode,
    output logic [WEIGHT_BITS-1:0] weights,
    output logic [AGE_WIDTH-1:0] threshold,
    output wire restart,
    input wire selector_armed,
    output wire malformed, unsupported
);
    localparam int WORDS = (WEIGHT_BITS+3)/4;
    localparam int CW = $clog2(WORDS+1);
    if (AGE_WIDTH < 1 || AGE_WIDTH > 4 || WEIGHT_BITS < 1 || WEIGHT_BITS > 16) begin : bad
        initial $fatal(1, "Policy image exceeds TT management encoding");
    end

    logic [CW-1:0] received;
    logic [4*WORDS-1:0] shadow;
    wire [1:0] index = command[5:4];
    wire [1:0] requested = command[1:0];
    wire supported = (requested == 0) || (requested == 1 && ENABLE_WRR)
                   || (requested == 2 && ENABLE_QOS) || (requested == 3 && ENABLE_ADAPTIVE);
    wire stage = pause && command[7:6] == 2'b01 && 3'(index) < 3'(WORDS) &&
                 (index == 0 || 3'(index) == 3'(received)) &&
                 (3'(index) != 3'(WORDS-1) || (command[3:0] >> (WEIGHT_BITS-4*(WORDS-1))) == 0);
    wire commit = pause && command[7:6] == 2'b11 && !selector_armed;
    wire complete = received == CW'(WORDS) && (command[5:2] >> AGE_WIDTH) == 0;
    assign restart = rst_n && commit && complete && supported;
    // Index zero explicitly restarts staging. A different operation aborts it.
    assign malformed = (pause && command[7:6] == 2'b01 && !stage)
                     || (commit && !complete) || (|received && !stage && !commit);
    assign unsupported = commit && complete && !supported;

    always_ff @(posedge clk) begin
        if (!rst_n || !stage) received <= '0;
        else received <= CW'(index) + 1'b1;
        // Commit requires consecutive words, so no reset or enable muxes
        // are needed on this history. The oldest nibble lands at bit zero.
        shadow <= (shadow >> 4) | ((4*WORDS)'(command[3:0]) << (4*(WORDS-1)));
        if (!rst_n) begin
            mode <= '0;
            weights <= '0;
            threshold <= '0;
        end else if (restart) begin
            mode <= requested;
            weights <= ENABLE_WRR ? shadow[WEIGHT_BITS-1:0] : '0;
            threshold <= ENABLE_ADAPTIVE && ENABLE_AGING ? command[2+:AGE_WIDTH] : '0;
        end
    end

    wire [15:0] image = 16'(weights);
    always_comb begin
        read_data = '0;
        if (rst_n && pause && command[7:6] == 2'b10)
            case (command[5:0])
                0: read_data = 8'({threshold,mode});
                1: read_data = image[7:0];
                2: read_data = image[15:8];
                default: read_data = '0;
            endcase
    end
endmodule
