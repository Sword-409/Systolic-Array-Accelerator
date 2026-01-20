`timescale 1ns / 1ps
module top_module #(
    parameter ROWS = 4,
    parameter COLS = 4,
    parameter DATA_WIDTH = 8,
    parameter ADDR_WIDTH = 6
)(
    input clk,
    input rst_n,

    input wr_en,
    input [ADDR_WIDTH-1:0] wr_addr,
    input [DATA_WIDTH-1:0] wr_data,

    input en_weight_load,
    input [ROWS*COLS*DATA_WIDTH-1:0] in_weight,
    input [$clog2(ROWS)-1:0] wr_row_sel,

    input start,
    output reg done,

    output [COLS*32-1:0] out_psum
);
    reg [ADDR_WIDTH-1:0] global_cnt;
    wire [ADDR_WIDTH-1:0] buffer_rd_addr [0:ROWS-1];
    wire [DATA_WIDTH-1:0] buffer_rd_data_raw [0:ROWS-1];
    wire [ROWS*DATA_WIDTH-1:0] array_in_bus;

    genvar i;
    generate 
        for(i = 0; i < ROWS; i=i+1) begin: input_buffer_inst
            assign buffer_rd_addr[i] = global_cnt - i;
            wire start_enable = ((global_cnt > i) && (state == S_RUN));
            input_buffer input_buffer_inst (
                .clk(clk),
                .rst_n(rst_n),
                .wr_en(wr_en && (wr_row_sel == i)),
                .wr_addr(wr_addr),
                .wr_data(wr_data),
                .rd_addr(buffer_rd_addr[i]),
                .rd_data(buffer_rd_data_raw[i])
            );
        assign array_in_bus[(i+1)*DATA_WIDTH-1:i*DATA_WIDTH] = start_enable ? buffer_rd_data_raw[i] : {DATA_WIDTH{1'b0}};
        end
    endgenerate

    wire [COLS*32-1:0] array_out_wire;
    reg  [COLS*32-1:0] accumulator;

    systolic_array #(
        .ROWS(ROWS),
        .COLS(COLS)
    ) systolic_array_inst (
        .clk(clk),
        .rst_n(rst_n),
        .in_data(array_in_bus),
        .in_psum({COLS*32{1'b0}}),
        .out_psum(array_out_wire),
        .in_weight(in_weight),
        .en_weight_load(en_weight_load)
    );

    localparam S_IDLE = 1'b0;
    localparam S_RUN = 1'b1;
    reg state;
    genvar k;
    generate
        for (k = 0; k < COLS; k = k + 1) begin : acc_logic
            always @(posedge clk or negedge rst_n) begin
                if (!rst_n) begin
                    accumulator[(k+1)*32-1 : k*32] <= 32'b0;
                end else begin
                    if (state == S_IDLE) begin
                        accumulator[(k+1)*32-1 : k*32] <= 32'b0;
                    end else if (state == S_RUN) begin
                        accumulator[(k+1)*32-1 : k*32] <= 
                            accumulator[(k+1)*32-1 : k*32] + 
                            array_out_wire[(k+1)*32-1 : k*32];
                    end
                end
            end
        end
    endgenerate

    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            global_cnt  <= 0;
            done        <= 1'b0;
            state       <= S_IDLE;
        end else begin
            case (state)
                S_IDLE: begin
                    done        <= 0;
                    global_cnt  <= 0;
                    if (start) begin
                        state <= S_RUN;
                    end
                end

                S_RUN: begin
                    if (global_cnt == {ADDR_WIDTH{1'b1}}) begin 
                        state <= S_IDLE;
                        done  <= 1;
                    end else begin
                        global_cnt <= global_cnt + 1;
                    end
                end
            endcase 
        end
    end

    assign out_psum = accumulator;

    `ifdef COCOTB_SIM
        initial begin
            $dumpfile("top_module.vcd");
            $dumpvars(0, top_module);
        end
    `endif
endmodule