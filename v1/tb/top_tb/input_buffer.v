module input_buffer(
    input clk,
    input rst_n,
    input wr_en,
    input [5:0] wr_addr,
    input [7:0] wr_data,
    input [5:0] rd_addr,
    output reg [7:0] rd_data
);
    reg [7:0] buffer_mem [0:63]; // 64*8-bit memory

    always @(posedge clk) begin
        if(wr_en) begin
            buffer_mem[wr_addr] <= wr_data;
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            rd_data <= 8'b0;
        end else begin
            rd_data <= buffer_mem[rd_addr];
        end
    end

endmodule