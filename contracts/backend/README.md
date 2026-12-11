# Backend integration

`openapi.yaml` describes the implemented versioned endpoints. Error bodies are `{"error":{"code":"...","message":"..."}}`. No pagination is applicable to the assistant; it returns up to four retrieved sources. The optional stream endpoint sends a complete validated answer as an SSE event, followed by `done`; it does not stream partial tokens. Set `LAW_API_TOKEN` to require a bearer token for v1 routes other than liveness. Without it, v1 access is restricted to loopback clients. The built-in server binds locally only; use an authenticated production gateway and enforce rate limiting there. The per-process IP limit is not a distributed abuse control. Legacy endpoints do not use the v1 token.

Legacy `/api/*` endpoints are unchanged and do not have the v1 validation guarantee. No client should treat a citation ID as proof that a claim follows from the cited text; the legal status and OCR/verification metadata must be shown to users.
