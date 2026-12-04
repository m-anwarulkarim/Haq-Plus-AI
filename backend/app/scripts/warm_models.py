"""Pre-download the embedding models into the cache volume (used by deploy/deploy.sh)."""

import time

from app.agents.warmup import warm_models


def main() -> None:
    started = time.time()
    warm_models()
    print(f"Embedding models cached in {time.time() - started:.0f}s")  # noqa: T201


if __name__ == "__main__":
    main()
