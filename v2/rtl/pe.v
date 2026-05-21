`timescale 1ns/1ps

module pe #(
    parameter DATA_WIDTH = 8,
    parameter PSUM_WIDTH = 32
)(
    input clk,
    input rst_n,

    input en_weight_load, // enable weight loading

    input [DATA_WIDTH-1:0] in_data,
    output reg [DATA_WIDTH-1:0] out_data, //pass-through data

    input [PSUM_WIDTH-1:0] in_psum,
    output reg [PSUM_WIDTH-1:0] out_psum, //psum

    input [DATA_WIDTH-1:0] in_weight
);
    reg [DATA_WIDTH-1:0] weight_reg;
    always @(posedge clk or negedge rst_n) begin //weight loading
        if(!rst_n)
            weight_reg <= {DATA_WIDTH{1'b0}};
        else if(en_weight_load)
            weight_reg <= in_weight;
    end

    always @(posedge clk or negedge rst_n) begin //pass-through data
        if(!rst_n)
            out_data <= {DATA_WIDTH{1'b0}};
        else
            out_data <= in_data;
    end

    always @(posedge clk or negedge rst_n) begin //psum
        if(!rst_n)
            out_psum <= {PSUM_WIDTH{1'b0}};
        else
            out_psum <= $signed(in_psum) + ($signed(in_data) * $signed(weight_reg));
    end
endmodule