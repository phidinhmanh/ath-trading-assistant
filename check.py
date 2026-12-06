"""Manually inspect a Testnet account."""

import os

import ccxt
from dotenv import load_dotenv


def main():
    load_dotenv()
    key = os.getenv("BINANCE_TESTNET_API_KEY")
    secret = os.getenv("BINANCE_TESTNET_API_SECRET")
    if not key or not secret:
        raise SystemExit("Configure Testnet credentials in the environment")
    client = ccxt.binance({"apiKey": key, "secret": secret,
                          "options": {"defaultType": "future", "adjustForTimeDifference": True}})
    client.enable_demo_trading(True)
    print("Available USDT:", client.fetch_balance()["free"].get("USDT", 0))


if __name__ == "__main__":
    main()
