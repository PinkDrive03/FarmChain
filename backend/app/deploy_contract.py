import json
from web3 import Web3
from .blockchain import ARTIFACT
from .settings import settings


def deploy():
    if not settings.rpc_url or not settings.private_key:
        raise RuntimeError("Configure RPC URL and a testnet-only writer key.")
    web3 = Web3(Web3.HTTPProvider(settings.rpc_url, request_kwargs={"timeout": 20}))
    if web3.eth.chain_id != settings.chain_id or settings.chain_id not in {
        31337,
        11155111,
    }:
        raise RuntimeError(
            "Only configured local chain 31337 or Sepolia 11155111 is allowed."
        )
    artifact = json.loads(ARTIFACT.read_text(encoding="utf-8"))
    account = web3.eth.account.from_key(settings.private_key)
    contract = web3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
    transaction = contract.constructor().build_transaction(
        {
            "from": account.address,
            "nonce": web3.eth.get_transaction_count(account.address, "pending"),
            "chainId": settings.chain_id,
            "gas": 1200000,
            "gasPrice": web3.eth.gas_price,
        }
    )
    signed = account.sign_transaction(transaction)
    tx_hash = web3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = web3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)
    if receipt.status != 1:
        raise RuntimeError("Contract deployment reverted.")
    print(
        json.dumps(
            {
                "chainId": settings.chain_id,
                "contractAddress": receipt.contractAddress,
                "txHash": Web3.to_hex(tx_hash),
                "blockNumber": receipt.blockNumber,
            }
        )
    )
