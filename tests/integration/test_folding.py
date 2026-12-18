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
"""Exercise native folding over stdio before and after a syntax error."""

from lsprotocol import types

from .lsp_helpers import (
    change_document,
    clear_diagnostics,
    open_document,
    wait_for_diagnostics,
)

SCHEMA = """\
package Types
type Item {
    labels String [1 .. 3]
}
"""

RECORDS = """\
package Types
section "Example" {
    Item example {
        labels = [
            "first",
            "second"
        ]
    }
}
"""


async def _assert_folds(client, uri, expected):
    ranges = await client.text_document_folding_range_async(
        types.FoldingRangeParams(
            text_document=types.TextDocumentIdentifier(uri=uri)
        )
    )
    assert ranges is not None
    assert list(ranges) == [
        types.FoldingRange(start_line=start, end_line=end)
        for start, end in expected
    ]


async def test_folding_ranges_follow_unsaved_edit(
    client, types_uri, sample_uri
):
    """An unrelated syntax error must not hide folds or leave them stale."""
    assert client.initialize_result.capabilities.folding_range_provider
    open_document(client, types_uri, SCHEMA)
    open_document(client, sample_uri, RECORDS)
    diagnostics = await wait_for_diagnostics(client, sample_uri)
    assert not any(
        d.severity == types.DiagnosticSeverity.Error for d in diagnostics
    )
    await _assert_folds(client, types_uri, [(1, 3)])
    expected = [(1, 8), (2, 7), (3, 6)]
    await _assert_folds(client, sample_uri, expected)

    clear_diagnostics(client, sample_uri)
    change_document(
        client,
        sample_uri,
        RECORDS.replace("package Types\n", "package Types\nItem broken\n"),
    )
    diagnostics = await wait_for_diagnostics(client, sample_uri)
    assert any(
        d.severity == types.DiagnosticSeverity.Error for d in diagnostics
    )
    await _assert_folds(
        client, sample_uri, [(start + 1, end + 1) for start, end in expected]
    )
