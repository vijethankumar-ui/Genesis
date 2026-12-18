"""Start GENESIS:  python -m app"""

import os

import uvicorn

if __name__ == "__main__":
    # One process on purpose: the vault's log has a single writer.
    hosted = bool(os.getenv("PORT") or os.getenv("RENDER") or os.getenv("VERCEL"))
    host = os.getenv("GENESIS_BIND") or ("0.0.0.0" if hosted else "127.0.0.1")
    uvicorn.run(
        "app.main:app",
        host=host,
        port=int(os.getenv("PORT", "8200")),
        proxy_headers=hosted,
        forwarded_allow_ips="*" if hosted else "127.0.0.1",
    )
