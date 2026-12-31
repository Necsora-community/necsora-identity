"""The MCP server exposes the API operations as tools, with the same auth and errors."""

import asyncio
import socket
import threading
import time

import httpx2
import pytest
import uvicorn
from mcp import Client
from mcp.client.streamable_http import streamable_http_client


@pytest.fixture
def server(settings, issuer, app_factory):
    app = app_factory(settings)
    issuer.install(app)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    uv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=uv.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not uv.started and time.time() < deadline:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/mcp"
    uv.should_exit = True
    thread.join(5)


def with_mcp(url, headers, scenario):
    async def main():
        async with (
            httpx2.AsyncClient(headers=headers) as http,
            Client(streamable_http_client(url, http_client=http)) as client,
        ):
            return await scenario(client)

    return asyncio.run(main())


def test_tools_match_api_operations(server, auth):
    async def scenario(client):
        return {tool.name: tool for tool in (await client.list_tools()).tools}

    tools = with_mcp(server, auth(auth.READ), scenario)
    assert set(tools) == {
        "createUser", "registerCurrentUser", "listUsers", "getUser", "updateUser", "deactivateUser",
        "reactivateUser",
        "registerAgentClient", "listAgentClients", "getAgentClient", "revokeAgentClient",
        "getUsage", "listCalls",
        "getAvatar", "putAvatar", "deleteAvatar",
        "createGroup", "listGroups", "getGroup",
        "addGroupMember", "removeGroupMember", "listGroupMembers", "listMemberGroups",
        "updateGroup", "deleteGroup",
        "setUpModuleGroups", "removeModuleGroups",
        "createRole", "listRoles", "getRole", "updateRole", "deleteRole", "assignRole",
        "unassignRole", "listRoleAssignments", "listDeclaredPermissions",
        "setUpModulePermissions", "removeModulePermissions", "checkPermission",
        "listSubjectPermissions",
        "createProfile", "listProfiles", "getProfile", "updateProfile", "deleteProfile",
        "addProfileRole", "removeProfileRole", "assignProfile", "unassignProfile",
        "listProfileAssignments",
        "addInheritedGroup", "removeInheritedGroup", "listInheritedGroups",
        "listInheritingGroups",
        "createMenuItem", "listMenuItems", "getMenuItem", "updateMenuItem", "deleteMenuItem",
        "addMenuItemRole", "removeMenuItemRole", "getSubjectMenu",
        "getInstallation", "installModule", "uninstallModule",
    }  # fmt: skip
    assert tools["listUsers"].annotations.read_only_hint is True
    # the application tenant is a required argument of every tenant operation; for the
    # account-level one it is only an optional filter
    for name, tool in tools.items():
        required = "tenantId" in tool.input_schema.get("required", [])
        account = {"getUsage", "listCalls", "getAvatar", "putAvatar", "deleteAvatar"}
        assert required is (name not in account), name


def test_agent_registers_a_person_and_finds_them(server, auth):
    headers = auth(auth.READ, auth.ADMIN, subject="agent-1")

    async def scenario(client):
        user = await client.call_tool(
            "createUser",
            {
                "tenantId": "fit-point",
                "body": {"email": "a@example.test", "displayName": "Ada", "externalSubject": "u1"},
            },
        )
        found = await client.call_tool(
            "listUsers", {"tenantId": "fit-point", "externalSubject": "u1"}
        )
        elsewhere = await client.call_tool(
            "listUsers", {"tenantId": "other", "externalSubject": "u1"}
        )
        return user, found, elsewhere

    user, found, elsewhere = with_mcp(server, headers, scenario)
    assert user.is_error is False
    assert [u["id"] for u in found.structured_content["items"]] == [user.structured_content["id"]]
    assert elsewhere.structured_content["items"] == []


def test_agent_without_admin_scope_gets_problem(server, auth):
    async def scenario(client):
        return await client.call_tool(
            "createUser",
            {"tenantId": "fit-point", "body": {"email": "a@example.test", "displayName": "Ada"}},
        )

    result = with_mcp(server, auth(auth.READ), scenario)
    assert result.is_error is True
    assert result.structured_content["status"] == 403


def test_mcp_requires_token(server):
    response = httpx2.post(
        server,
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        headers={"Accept": "application/json, text/event-stream"},
    )
    assert response.status_code == 401
