# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Organizations, users, memberships with roles (`owner`, `admin`, `member`, `viewer`) and agent clients with an accountable owner and a fixed list of scopes
- Lookup of a person by identity-provider subject (`listUsers?externalSubject=`)
- Deactivating a user, or removing them from an organization, revokes the agents they own
- Events: `organization.created`, `user.created`, `user.deactivated`, `agent-client.registered`, `agent-client.revoked`
- MCP tools for every operation
