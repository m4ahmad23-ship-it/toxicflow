// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @notice Emits the Uniswap v3 pool `Swap` event with caller-chosen values.
/// @dev Exists only to produce real EVM logs with known inputs, so the Python
///      decoder is tested against the EVM's own ABI encoding rather than a
///      second Python implementation of it.
contract SwapEmitter {
    event Swap(
        address indexed sender,
        address indexed recipient,
        int256 amount0,
        int256 amount1,
        uint160 sqrtPriceX96,
        uint128 liquidity,
        int24 tick
    );

    function emitSwap(
        address recipient,
        int256 amount0,
        int256 amount1,
        uint160 sqrtPriceX96,
        uint128 liquidity,
        int24 tick
    ) external {
        emit Swap(msg.sender, recipient, amount0, amount1, sqrtPriceX96, liquidity, tick);
    }
}
