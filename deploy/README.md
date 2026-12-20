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

## Tell the catalog where it runs

After deploying, run the **report-deployment** workflow of this repository (Actions -> Run
workflow): environment `test`, and the URL where identity is reachable. It needs the secret
`CATALOG_REPORT_KEY` in the repository or the organization. From then on an agent can ask the
catalog "where does necsora-identity run?" and get the environment, the deployed version and
whether it is the latest.

When the component is taken down, run the same workflow with the action `remove`.
