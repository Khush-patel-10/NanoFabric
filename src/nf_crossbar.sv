// Each output uses its own arbiter grant. Bit i selects input i.
// Multi-hot masks OR the flits. Router control must prohibit multi-hot
// grants and duplicate consumption of one input across both outputs.
module nf_crossbar #(
    parameter int unsigned DATA_WIDTH = 4
) (
    input  logic [DATA_WIDTH-1:0] in0_flit,
    input  logic [DATA_WIDTH-1:0] in1_flit,
    input  logic [1:0]            out0_sel,
    input  logic [1:0]            out1_sel,
    output logic [DATA_WIDTH-1:0] out0_flit,
    output logic [DATA_WIDTH-1:0] out1_flit
);
    assign out0_flit = ({DATA_WIDTH{out0_sel[0]}} & in0_flit) |
                       ({DATA_WIDTH{out0_sel[1]}} & in1_flit);
    assign out1_flit = ({DATA_WIDTH{out1_sel[0]}} & in0_flit) |
                       ({DATA_WIDTH{out1_sel[1]}} & in1_flit);
endmodule
