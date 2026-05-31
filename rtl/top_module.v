module top_module #(
    parameter ROWS = 4,
    parameter COLS = 4,
    parameter DATA_WIDTH = 8,
    parameter PSUM_WIDTH = 32,
    parameter DEPTH = 64,

    parameter ROW_WIDTH  = $clog2(ROWS),
    parameter COL_WIDTH  = $clog2(COLS),
    parameter ADDR_WIDTH = $clog2(DEPTH)
)(
    input clk,
    input rst_n,

    input cfg_valid,
    output reg cfg_ready,
    input [ADDR_WIDTH:0] cfg_depth, // actual vector length, can represent DEPTH

    input start,
    output reg busy,
    output reg done,

    input weight_valid,
    output reg weight_ready,
    input [DATA_WIDTH-1:0] weight_data,
    input [ROW_WIDTH-1:0] weight_row,
    input [COL_WIDTH-1:0] weight_col,

    input act_valid,
    output reg act_ready,
    input [DATA_WIDTH-1:0] act_data,
    input [ROW_WIDTH-1:0] act_row,
    input [ADDR_WIDTH-1:0] act_addr,

    output reg result_valid,
    input result_ready,
    output reg [PSUM_WIDTH-1:0] result_data,
    output reg [ADDR_WIDTH-1:0] result_row,
    output reg [COL_WIDTH-1:0] result_col,
    output reg result_last
);
    localparam S_IDLE   = 2'd0;
    localparam S_RUN    = 2'd1;
    localparam S_RESULT = 2'd2;
    localparam OUTPUT_LATENCY = ROWS + 1;
    reg [1:0] state;
    reg [1:0] next_state;

    reg [ADDR_WIDTH:0] active_depth;
    reg [ADDR_WIDTH:0] global_cnt; 
    reg [ADDR_WIDTH+COL_WIDTH:0] result_cnt;
    reg [ROWS*COLS*DATA_WIDTH-1:0] weight_bus;
    reg [PSUM_WIDTH-1:0] result_buffer [0:DEPTH-1][0:COLS-1];

    integer c;

    wire [ADDR_WIDTH-1:0] buffer_rd_addr [0:ROWS-1];
    wire [DATA_WIDTH-1:0] buffer_rd_data [0:ROWS-1];
    wire [ROWS*DATA_WIDTH-1:0] array_in_bus;
    wire [COLS*PSUM_WIDTH-1:0] array_out_bus;

    // reset
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S_IDLE;
        end else begin
            state <= next_state;
        end
    end

    // global_cnt
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            active_depth <= DEPTH;
            global_cnt   <= 0;
        end else begin
            if (state == S_IDLE) begin
                global_cnt <= 0;

                if (cfg_valid && cfg_ready) begin
                    active_depth <= cfg_depth;
                end
            end else if (state == S_RUN) begin
                global_cnt <= global_cnt + 1'b1;
            end
        end
    end

    // result_cnt
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            result_cnt <= 0;
        end else begin
            if (state == S_IDLE) begin
                result_cnt <= 0;
            end else if (state == S_RESULT) begin
                if (result_valid && result_ready) begin
                    if (result_cnt == active_depth * COLS - 1) begin
                        result_cnt <= 0;
                    end else begin
                        result_cnt <= result_cnt + 1'b1;
                    end
                end
            end
        end
    end

    // weight_bus
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            weight_bus <= {ROWS*COLS*DATA_WIDTH{1'b0}};
        end else begin
            if (state == S_IDLE) begin
                if (weight_valid && weight_ready) begin
                    weight_bus[(weight_row * COLS + weight_col) * DATA_WIDTH +: DATA_WIDTH] <= weight_data;
                end
            end
        end
    end

    // result_buffer capture
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            for (c = 0; c < COLS; c = c + 1) begin
                result_buffer[0][c] <= {PSUM_WIDTH{1'b0}};
            end
        end else begin
            if (state == S_RUN) begin
                for (c = 0; c < COLS; c = c + 1) begin
                    if ((global_cnt >= OUTPUT_LATENCY + c) &&
                        (global_cnt < OUTPUT_LATENCY + c + active_depth)) begin
                        result_buffer[global_cnt - OUTPUT_LATENCY - c][c] <= array_out_bus[(c+1)*PSUM_WIDTH-1 -: PSUM_WIDTH];
                    end
                end
            end
        end
    end


    // input buffer generation
    genvar i;
    generate
        for (i = 0; i < ROWS; i = i + 1) begin : input_buffer_gen
            assign buffer_rd_addr[i] = global_cnt[ADDR_WIDTH-1:0] - i;

            input_buffer #(
                .DATA_WIDTH(DATA_WIDTH),
                .DEPTH(DEPTH),
                .ADDR_WIDTH(ADDR_WIDTH)
            ) input_buffer_inst (
                .clk(clk),
                .rst_n(rst_n),

                .wr_en(act_valid && act_ready && (act_row == i)),
                .wr_addr(act_addr),
                .wr_data(act_data),

                .rd_addr(buffer_rd_addr[i]),
                .rd_data(buffer_rd_data[i])
            );

            assign array_in_bus[(i+1)*DATA_WIDTH-1 : i*DATA_WIDTH] =
                ((state == S_RUN) && (global_cnt > i) && ((global_cnt - i) <= active_depth)) ? buffer_rd_data[i] : {DATA_WIDTH{1'b0}};
        end
    endgenerate

    // systolic array instance
    systolic_array #(
        .DATA_WIDTH(DATA_WIDTH),
        .PSUM_WIDTH(PSUM_WIDTH),
        .ROWS(ROWS),
        .COLS(COLS)
    ) systolic_array_inst (
        .clk(clk),
        .rst_n(rst_n),

        .in_data(array_in_bus),
        .in_psum({COLS*PSUM_WIDTH{1'b0}}),
        .out_psum(array_out_bus),

        .in_weight(weight_bus),
        .en_weight_load(state == S_IDLE)
    );

    // state transition
    always @(*) begin
        next_state = state;
        case (state)
            S_IDLE: begin
                if (start) begin
                    next_state = S_RUN;
                end
            end

            S_RUN: begin
                if (global_cnt == OUTPUT_LATENCY + active_depth + COLS - 2) begin
                    next_state = S_RESULT;
                end
            end

            S_RESULT: begin
                if (result_valid && result_ready && (result_cnt == active_depth*COLS - 1)) begin
                    next_state = S_IDLE;
                end
            end

            default: begin
                next_state = S_IDLE;
            end
        endcase
    end

    // output control
    always @(*) begin
        cfg_ready    = 1'b0;
        weight_ready = 1'b0;
        act_ready    = 1'b0;
        busy         = 1'b0;
        done         = 1'b0;

        result_valid = 1'b0;
        result_data  = {PSUM_WIDTH{1'b0}};
        result_row   = {ADDR_WIDTH{1'b0}};
        result_col   = {COL_WIDTH{1'b0}};
        result_last  = 1'b0;

        case (state)
            S_IDLE: begin
                cfg_ready    = 1'b1;
                weight_ready = 1'b1;
                act_ready    = 1'b1;
                busy         = 1'b0;
            end

            S_RUN: begin
                busy = 1'b1;
            end

            S_RESULT: begin
                busy         = 1'b1;
                result_valid = 1'b1;
                result_row   = result_cnt / COLS;
                result_col   = result_cnt % COLS;
                result_last  = (result_cnt == active_depth * COLS - 1);
                result_data = result_buffer[result_cnt / COLS][result_cnt % COLS];

                if (result_valid && result_ready && (result_cnt == active_depth * COLS - 1)) begin
                    done = 1'b1;
                end
            end

            default: begin
                cfg_ready    = 1'b0;
                weight_ready = 1'b0;
                act_ready    = 1'b0;
                busy         = 1'b0;
            end
        endcase
    end

endmodule
