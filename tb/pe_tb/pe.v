`timescale 1ns / 1ps
module pe(
    input clk,
    input rst_n,

    input en_weight_load, // enable weight loading

    input [7:0] in_data,
    output reg [7:0] out_data, //pass-through data

    input [31:0] in_psum,
    output reg [31:0] out_psum, //psum

    input [7:0] in_weight
);
    reg [7:0] weight_reg;

    always @(posedge clk or negedge rst_n) begin //weight loading
        if(!rst_n)
            weight_reg <= 8'b0;
        else if(en_weight_load)
            weight_reg <= in_weight;
    end

    always @(posedge clk or negedge rst_n) begin //pass-through data
        if(!rst_n)
            out_data <= 8'b0;
        else
            out_data <= in_data;
    end

    always @(posedge clk or negedge rst_n) begin //psum
        if(!rst_n)
            out_psum <= 32'b0;
        else
            out_psum <= $signed(in_psum) + ($signed(in_data) * $signed(weight_reg));
    end

    initial begin
        $dumpfile("pe.vcd");
        $dumpvars(0, pe);
    end
endmodule