// Common synthesis defaults. The TT transport itself remains two fixed lanes.
`define NF_V2_PARAMS \
    parameter int NUM_INPUTS = 2, NUM_OUTPUTS = 2, FLIT_WIDTH = 3, \
                  NUM_VCS = 2, FIFO_DEPTH = 1, CREDIT_DEPTH = 2, \
                  WEIGHT_WIDTH = 2, AGE_WIDTH = 3, \
    parameter bit ENABLE_WRR = 1, ENABLE_QOS = 1, \
                  ENABLE_AGING = 1, ENABLE_ADAPTIVE = 1
