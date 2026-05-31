module input_buffer #(
    parameter DATA_WIDTH = 8,
    parameter DEPTH = 64,
    parameter ADDR_WIDTH = $clog2(DEPTH)
)(
    input clk,
    input rst_n,
    input wr_en,
    input [ADDR_WIDTH-1:0] wr_addr,
    input [DATA_WIDTH-1:0] wr_data,
    input [ADDR_WIDTH-1:0] rd_addr,
    output reg [DATA_WIDTH-1:0] rd_data
);
    reg [DATA_WIDTH-1:0] buffer_mem [0:DEPTH-1]; // DEPTH*DATA_WIDTH-bit memory

    always @(posedge clk) begin
        if(wr_en) begin
            buffer_mem[wr_addr] <= wr_data;
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            rd_data <= {DATA_WIDTH{1'b0}};
        end else begin
            rd_data <= buffer_mem[rd_addr];
        end
    end

endmodule