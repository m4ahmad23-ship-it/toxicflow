// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {Test, Vm} from "forge-std/Test.sol";
import {SwapEmitter} from "../src/SwapEmitter.sol";

contract SwapEmitterTest is Test {
    // The constant the Python decoder filters on (src/toxicflow/abi.py).
    bytes32 internal constant SWAP_TOPIC0 = 0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67;

    SwapEmitter internal emitter;

    function setUp() public {
        emitter = new SwapEmitter();
    }

    function test_Topic0IsKeccakOfSignature() public pure {
        assertEq(keccak256("Swap(address,address,int256,int256,uint160,uint128,int24)"), SWAP_TOPIC0);
    }

    function test_LogLayout() public {
        address recipient = address(0xBEEF);

        vm.recordLogs();
        emitter.emitSwap(recipient, 2_006_000_000, -1 ether, 1234567890123456789012345678901234, 987654321987654321, -201_234);
        Vm.Log[] memory logs = vm.getRecordedLogs();

        assertEq(logs.length, 1);
        // topic0 plus the two indexed addresses; the other five fields are data
        assertEq(logs[0].topics.length, 3);
        assertEq(logs[0].topics[0], SWAP_TOPIC0);
        assertEq(logs[0].topics[1], bytes32(uint256(uint160(address(this)))));
        assertEq(logs[0].topics[2], bytes32(uint256(uint160(recipient))));
        assertEq(logs[0].data.length, 5 * 32);
        assertEq(
            logs[0].data,
            abi.encode(
                int256(2_006_000_000),
                int256(-1 ether),
                uint160(1234567890123456789012345678901234),
                uint128(987654321987654321),
                int24(-201_234)
            )
        );
    }

    function testFuzz_DataRoundTrips(int256 amount0, int256 amount1, uint160 sqrtPriceX96, uint128 liquidity, int24 tick)
        public
    {
        vm.recordLogs();
        emitter.emitSwap(address(this), amount0, amount1, sqrtPriceX96, liquidity, tick);
        Vm.Log[] memory logs = vm.getRecordedLogs();

        (int256 a0, int256 a1, uint160 price, uint128 liq, int24 t) =
            abi.decode(logs[0].data, (int256, int256, uint160, uint128, int24));
        assertEq(a0, amount0);
        assertEq(a1, amount1);
        assertEq(price, sqrtPriceX96);
        assertEq(liq, liquidity);
        assertEq(t, tick);
    }
}
