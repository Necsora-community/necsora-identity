# Deploying necsora-identity

One server, one environment (for example `test`): identity and its own Postgres.

```bash
git clone https://github.com/Necsora-community/necsora-identity && cd necsora-identity
git checkout main   # or a release tag newer than v0.18.0, which lacks the sign-in settings
cd deploy && cp .env.example .env && chmod 600 .env     # fill in the values
docker compose up -d --build
curl http://127.0.0.1:8082/ready
```

The image is built from the checkout, which works while the GHCR package is private. Tokens are
verified against `OIDC_ISSUER_URL` with the audience `OIDC_AUDIENCE`; every call needs
`necsora-identity:read` or `necsora-identity:admin`.

## Sign-in

The same address serves the frontend. For people to sign in, set
`NECSORA_IDENTITY_FRONTEND_CLERK_PUBLISHABLE_KEY`, and make the tokens of Clerk carry `aud` (the
value of `OIDC_AUDIENCE`), `tid` and `scope`, in the session token or in a JWT template named in
`NECSORA_IDENTITY_FRONTEND_CLERK_JWT_TEMPLATE`. Give the first administrator
`necsora-identity:admin` in Clerk.

For the synchronization with Clerk (see the [main README](../README.md#clerk)), set
`NECSORA_IDENTITY_CLERK_CUSTOMER`, and run compose through your secret manager so that it provides
`NECSORA_IDENTITY_CLERK_SECRET_KEY`:

```bash
<secret-manager run command> docker compose up -d --build
```

## Tell the catalog where it runs

After deploying, run the **report-deployment** workflow of this repository (Actions -> Run
workflow): environment `test`, and the URL where identity is reachable. It needs the secret
`CATALOG_REPORT_KEY` in the repository or the organization. From then on an agent can ask the
catalog "where does necsora-identity run?" and get the environment, the deployed version and
whether it is the latest.

When the component is taken down, run the same workflow with the action `remove`.
