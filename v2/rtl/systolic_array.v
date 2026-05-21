module systolic_array #(
    parameter DATA_WIDTH = 8,
    parameter PSUM_WIDTH = 32,
    parameter ROWS = 4,
    parameter COLS = 4
)(
    input clk,
    input rst_n,
    input [ROWS*DATA_WIDTH-1:0] in_data,
    input [COLS*PSUM_WIDTH-1:0] in_psum,
    output [COLS*PSUM_WIDTH-1:0] out_psum,
    input [ROWS*COLS*DATA_WIDTH-1:0] in_weight,
    input en_weight_load
);

    wire [DATA_WIDTH-1:0] d_wire [0:ROWS-1][0:COLS];
    wire [PSUM_WIDTH-1:0] p_wire [0:ROWS][0:COLS-1];
    wire [DATA_WIDTH-1:0] w_wire [0:ROWS-1][0:COLS-1];

    genvar k, m;
    generate
        for(k = 0; k < ROWS; k = k + 1) begin : data_unpack
            assign d_wire[k][0] = in_data[(k+1)*DATA_WIDTH-1 : k*DATA_WIDTH];
        end

        for(k = 0; k < COLS; k = k + 1) begin : psum_unpack
            assign p_wire[0][k] = in_psum[(k+1)*PSUM_WIDTH-1 : k*PSUM_WIDTH];
        end

        for(k = 0; k < ROWS; k = k + 1) begin : weight_row
            for(m = 0; m < COLS; m = m + 1) begin : weight_col
                assign w_wire[k][m] = in_weight[((k*COLS + m) + 1)*DATA_WIDTH-1 : (k*COLS + m)*DATA_WIDTH];
            end
        end
    endgenerate

    genvar i, j;
    generate
        for(i = 0; i < ROWS; i = i + 1) begin : row_loop
            for(j = 0; j < COLS; j = j + 1) begin : col_loop
                pe #(
                    .DATA_WIDTH(DATA_WIDTH),
                    .PSUM_WIDTH(PSUM_WIDTH)
                ) pe_inst (
                    .clk(clk),
                    .rst_n(rst_n),
                    .en_weight_load(en_weight_load),
                    .in_weight(w_wire[i][j]),
                    .in_data(d_wire[i][j]),
                    .out_data(d_wire[i][j+1]),
                    .in_psum(p_wire[i][j]),
                    .out_psum(p_wire[i+1][j])
                );
            end
        end
    endgenerate

    generate
        for(k = 0; k < COLS; k = k + 1) begin : output_pack
            assign out_psum[(k+1)*PSUM_WIDTH-1 : k*PSUM_WIDTH] = p_wire[ROWS][k];
        end
    endgenerate
endmodule