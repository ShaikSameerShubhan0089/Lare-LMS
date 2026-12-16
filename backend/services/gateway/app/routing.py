"""Longest-prefix router: map an incoming path to an upstream base URL."""
from __future__ import annotations

from .config import GatewayConfig


class Router:
    def __init__(self, cfg: GatewayConfig):
        self.cfg = cfg
        # Pre-sort prefixes longest-first for greedy matching.
        self._prefixes = sorted(cfg.ROUTES.keys(), key=len, reverse=True)

    def resolve_key(self, path: str) -> str | None:
        """Return the upstream service key for a path, or None if unknown."""
        for prefix in self._prefixes:
            if path == prefix or path.startswith(prefix):
                return self.cfg.ROUTES[prefix]
        return None

    def resolve(self, path: str) -> str | None:
        """Return the upstream base URL for a path, or None if unknown."""
        key = self.resolve_key(path)
        return self.cfg.UPSTREAMS.get(key) if key else None

    def is_public(self, path: str) -> bool:
        return any(path.startswith(p) for p in self.cfg.PUBLIC_PREFIXES)
