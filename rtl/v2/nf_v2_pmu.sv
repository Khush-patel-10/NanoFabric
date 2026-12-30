// PMU state has no path back to packet scheduling or flow control.
module nf_v2_pmu #(
    parameter bit EXTENDED = 0,
    parameter int CYCLE_CNT_WIDTH = 8, EVENT_CNT_WIDTH = 8, NUM_EVENT_CNTS = 2
) (
    input wire clk, rst_n, pause,
    input wire [7:0] command,
    input wire [(EXTENDED ? 32 : 16)-1:0] events,
    output logic [7:0] read_data,
    output logic armed
);
    if (CYCLE_CNT_WIDTH < 1 || CYCLE_CNT_WIDTH > 24 ||
        EVENT_CNT_WIDTH < 1 || EVENT_CNT_WIDTH > 24 ||
        NUM_EVENT_CNTS < 1 || NUM_EVENT_CNTS > (EXTENDED ? 1 : 2)) begin : bad
        initial $fatal(1, "PMU counter geometry exceeds GPIO map");
    end

    localparam int SEL = EXTENDED ? 4 : 3;
    logic enabled;
    logic [SEL*NUM_EVENT_CNTS-1:0] selects;
    wire access = pause && command[7:4] == 4'h9;
    wire [3:0] addr = command[3:0];
    wire clear = access && addr == 4;
    wire count = enabled && !pause;
    always_ff @(posedge clk) begin
        if (!rst_n) begin
            enabled <= 1'b0;
            armed <= 1'b0;
            selects <= '0;
        end else begin
            armed <= access && addr == 5;
            if (access && addr[3:1] == 3'b001) enabled <= !addr[0];
            // 95 cancels any staged policy, so this payload cannot commit it.
            if (armed && pause && command[7:6] == 2'b11)
                selects <= command[SEL*NUM_EVENT_CNTS-1:0];
        end
    end

    wire [NUM_EVENT_CNTS:0] overflow;
    wire [23:0] values [0:NUM_EVENT_CNTS];
    for (genvar k=0; k<=NUM_EVENT_CNTS; k++) begin : counter
        localparam int W = k == 0 ? CYCLE_CNT_WIDTH : EVENT_CNT_WIDTH;
        logic [W-1:0] value;
        logic wrapped;
        wire [1:0] increment;
        wire measure;
        if (k == 0) begin : cycles
            assign increment = 1;
            assign measure = count;
        end else begin : event_count
            wire [SEL-1:0] sel = selects[SEL*(k-1)+:SEL];
            assign increment = events[{sel,1'b0}+:2];
            // Selector 7 observes faults even on management edges.
            assign measure = count || (enabled && sel == SEL'(7));
        end
        // Increment by zero while frozen. Only a single carry can reach bit 1.
        wire [1:0] step = increment & {2{measure}};
        // Compute the carry directly from both pulses and the low bit.
        wire carry = EXTENDED ? ((&step) | ((|step) & value[0])) :
                                (step[1] | (step[0] & value[0]));
        wire [W:0] sum;
        assign sum[0] = value[0] ^ (EXTENDED ? ^step : step[0]);
        assign sum[W:1] = (value >> 1) + W'(carry);
        always_ff @(posedge clk) begin
            if (!rst_n || clear) begin
                value <= '0;
                wrapped <= 1'b0;
            end else begin
                value <= sum[W-1:0];
                wrapped <= wrapped | sum[W];
            end
        end
        assign overflow[k] = wrapped;
        assign values[k] = 24'(value);
    end

    always_comb begin
        read_data = '0;
        if (rst_n && access) begin
            read_data = ({8{addr == 0}} & 8'({overflow,enabled})) |
                        ({8{addr == 1}} & 8'(selects));
            for (int k=0; k<=NUM_EVENT_CNTS; k++)
                for (int b=0; b<3; b++)
                    read_data = read_data | ({8{addr == 4'(6+3*k+b)}} & values[k][8*b+:8]);
        end
    end
endmodule
