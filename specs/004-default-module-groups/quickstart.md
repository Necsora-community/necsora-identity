# Quickstart: validate admin and users

Prerequisites: 001 to 003 implemented. Use `make test`: administration without the token
permission needs real tokens, which `make dev` does not check.

| # | Do | Expect |
|---|---|---|
| 1 | Set up `gym` with no groups | `admin` and `users`, predefined |
| 2 | Add a person to `gym` `admin`; check a permission of `gym`, then of `shop` | allowed, then not |
| 3 | Declare a new permission of `gym` | the same person has it |
| 4 | Add a person to `users` | no permission from that alone |
| 5 | Install identity; add a person to its `admin`; with their token without the admin scope, create a role | 201; 403 in another tenant |
| 6 | Delete or rename `admin` | 409 |
