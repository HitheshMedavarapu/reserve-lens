import os
from datetime import datetime, timezone

import httpx
from web3 import Web3

POOL = "aa70268e-4b52-42bf-a116-608b370f9501"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
ATOKEN = "0x98C23E9d8f34FEFb1B7BD6a91B7FF122F4e16F5c"


def read_market():
    response = httpx.get(f"https://yields.llama.fi/chart/{POOL}", timeout=12)
    response.raise_for_status()
    history = [
        {"date": p["timestamp"][:10], "apy": p["apy"], "tvl": p["tvlUsd"]}
        for p in response.json()["data"][-30:]
    ]
    w = Web3(
        Web3.HTTPProvider(
            os.getenv("ETH_RPC_URL") or "https://ethereum-rpc.publicnode.com",
            request_kwargs={"timeout": 8},
        )
    )
    if w.eth.chain_id != 1:
        raise ValueError("Ethereum mainnet required")
    block = w.eth.get_block("latest")

    def read(address, signature, args=b""):
        data = Web3.keccak(text=signature)[:4] + args
        result = w.eth.call(
            {"to": Web3.to_checksum_address(address), "data": data},
            block_identifier=block.number,
        )
        if len(result) != 32:
            raise ValueError("Invalid ERC20 response")
        return int.from_bytes(result, "big") / 1e6

    cash = read(USDC, "balanceOf(address)", bytes.fromhex(ATOKEN[2:]).rjust(32, b"\0"))
    supply = read(ATOKEN, "totalSupply()")
    return dict(
        history=history,
        cash=cash,
        supply=supply,
        block=block.number,
        observed=datetime.fromtimestamp(block.timestamp, timezone.utc).isoformat(),
    )


if __name__ == "__main__":
    import json

    print(json.dumps(read_market(), indent=2))
