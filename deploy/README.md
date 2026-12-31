# Deploying necsora-identity

One server, one environment (for example `test`): identity and its own Postgres.

```bash
git clone https://github.com/Necsora-community/necsora-identity && cd necsora-identity
git checkout v0.2.0
cd deploy && cp .env.example .env && chmod 600 .env     # fill in the values
docker compose up -d --build
curl http://127.0.0.1:8082/ready
```

The image is built from the checkout, which works while the GHCR package is private. Tokens are
verified against `OIDC_ISSUER_URL` with the audience `OIDC_AUDIENCE`; every call needs
`necsora-identity:read` or `necsora-identity:admin`.
