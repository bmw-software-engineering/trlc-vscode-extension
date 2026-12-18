# *******************************************************************************
# TRLC VSCode Extension
# Copyright (C) 2026 Bayerische Motoren Werke Aktiengesellschaft (BMW AG)
#
# This file is part of the TRLC VSCode Extension.
#
# The TRLC VSCode Extension is free software: you can redistribute it
# and/or modify it under the terms of the GNU General Public License
# as published by the Free Software Foundation, either version 3 of
# the License, or (at your option) any later version.
#
# The TRLC VSCode Extension is distributed in the hope that it will be
# useful, but WITHOUT ANY WARRANTY; without even the implied warranty
# of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with TRLC. If not, see <https://www.gnu.org/licenses/>.
# *******************************************************************************
"""Run the same LSP compatibility scenarios against isolated TRLC versions."""

# pylint: disable=missing-class-docstring,missing-function-docstring
# pylint: disable=redefined-outer-name  # pytest fixture names must match the fixture function name for injection

import asyncio
import os
import shutil
import sys
from pathlib import Path

import pytest
import pytest_lsp
import trlc.version
from lsprotocol import types
from pytest_lsp import ClientServerConfig, LanguageClient, client_capabilities

from server.token_utils import uri_from_file

FIXTURES = Path(__file__).parent / "fixtures"
EXPECTED_VERSION = os.environ["TRLC_COMPATIBILITY_EXPECTED_VERSION"]


def _server_env() -> dict:
    return dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))


def _initialize_params(workspace: Path) -> types.InitializeParams:
    return types.InitializeParams(
        capabilities=client_capabilities("visual-studio-code"),
        root_uri=uri_from_file(str(workspace)),
        workspace_folders=[
            types.WorkspaceFolder(
                uri=uri_from_file(str(workspace)), name=workspace.name
            )
        ],
    )


@pytest.fixture
def workspace(tmp_path: Path, request) -> Path:
    scenario = request.param
    workspace = tmp_path / scenario
    shutil.copytree(FIXTURES / scenario, workspace)
    return workspace


@pytest_lsp.fixture(
    config=ClientServerConfig(
        server_command=[sys.executable, "-m", "server", "--stdio"],
        server_env=_server_env(),
    ),
)
async def client(client: LanguageClient, workspace: Path):
    client.initialize_result = await client.initialize_session(
        _initialize_params(workspace)
    )
    yield
    await client.shutdown_session()


async def _wait_for_diagnostics(
    client: LanguageClient, uri: str
) -> list[types.Diagnostic]:
    async def poll() -> None:
        while uri not in client.diagnostics:
            await client.wait_for_notification(
                "textDocument/publishDiagnostics"
            )

    await asyncio.wait_for(poll(), timeout=20)
    return list(client.diagnostics[uri])


def _open_document(client: LanguageClient, uri: str, text: str) -> None:
    client.text_document_did_open(
        types.DidOpenTextDocumentParams(
            text_document=types.TextDocumentItem(
                uri=uri, language_id="trlc", version=1, text=text
            )
        )
    )


@pytest.mark.parametrize(
    ("workspace", "tuple_union_has_errors"),
    [
        ("common", False),
        ("tuple_union", EXPECTED_VERSION == "3.0.1"),
    ],
    indirect=["workspace"],
)
@pytest.mark.asyncio
async def test_language_server_compatibility(
    client: LanguageClient, workspace: Path, tuple_union_has_errors: bool
) -> None:
    assert trlc.version.TRLC_VERSION == EXPECTED_VERSION

    rsl_path = workspace / "types.rsl"
    trlc_path = workspace / "sample.trlc"
    rsl_uri = uri_from_file(str(rsl_path))
    trlc_uri = uri_from_file(str(trlc_path))
    _open_document(client, rsl_uri, rsl_path.read_text(encoding="utf-8"))
    _open_document(client, trlc_uri, trlc_path.read_text(encoding="utf-8"))

    rsl_diagnostics = await _wait_for_diagnostics(client, rsl_uri)
    trlc_diagnostics = await _wait_for_diagnostics(client, trlc_uri)
    rsl_has_errors = any(
        diagnostic.severity == types.DiagnosticSeverity.Error
        for diagnostic in rsl_diagnostics
    )
    trlc_has_errors = any(
        diagnostic.severity == types.DiagnosticSeverity.Error
        for diagnostic in trlc_diagnostics
    )

    messages = [
        diagnostic.message for diagnostic in rsl_diagnostics + trlc_diagnostics
    ]
    if tuple_union_has_errors:
        assert rsl_has_errors, messages
    else:
        assert not rsl_has_errors and not trlc_has_errors, messages
