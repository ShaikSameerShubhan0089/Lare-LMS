"""A small OpenAPI 3 document built from the Flask url_map (FR §6: documented API)."""
from __future__ import annotations

import re

from .routes._common import P

_PARAM = re.compile(r"<(?:[a-z]+:)?([a-zA-Z_]+)>")


def build(app) -> dict:
    paths: dict = {}
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith(P):
            continue
        path = _PARAM.sub(r"{\1}", rule.rule)
        params = [{"name": n, "in": "path", "required": True, "schema": {"type": "string"}}
                  for n in _PARAM.findall(rule.rule)]
        view = app.view_functions.get(rule.endpoint)
        doc = ((view.__doc__ or "").strip().splitlines() or [""])[0] if view else ""
        public = "/public/" in rule.rule or rule.rule.endswith("openapi.json")
        for m in sorted((rule.methods or set()) - {"HEAD", "OPTIONS"}):
            op = {"operationId": rule.endpoint.split(".")[-1] + "_" + m.lower(),
                  "summary": doc or rule.endpoint.split(".")[-1].replace("_", " "),
                  "parameters": params, "responses": {"200": {"description": "OK"}}}
            if not public:
                op["security"] = [{"bearer": []}]
            paths.setdefault("/api" + path, {})[m.lower()] = op
    return {"openapi": "3.0.3",
            "info": {"title": "LARE Workshop & Event Management API", "version": "1.0"},
            "components": {"securitySchemes": {"bearer": {"type": "http", "scheme": "bearer"}}},
            "paths": dict(sorted(paths.items()))}
