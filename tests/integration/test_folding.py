# *******************************************************************************
# TRLC VSCode Extension
# Copyright (C) 2026 Bayerische Motoren Werke Aktiengesellschaft (BMW AG)
#
# This file is part of the TRLC VSCode Extension.
#
# The TRLC VSCode Extension is free software: you can redistribute it
# and/or modify it under the terms of the GNU General Public License
# as published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# The TRLC VSCode Extension is distributed in the hope that it will be
# useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with TRLC. If not, see <https://www.gnu.org/licenses/>.
# *******************************************************************************
"""Exercise native folding over stdio before and after a syntax error."""

import pytest
from lsprotocol import types

from .lsp_helpers import open_document, wait_for_diagnostics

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


@pytest.mark.parametrize("broken", [False, True])
async def test_folding_ranges(client, types_uri, sample_uri, broken):
    """An unrelated, incomplete record must not suppress complete folds."""
    assert client.initialize_result.capabilities.folding_range_provider
    open_document(client, types_uri, SCHEMA)
    source = RECORDS + ("Item unfinished {\n" if broken else "")
    open_document(client, sample_uri, source)
    diagnostics = await wait_for_diagnostics(client, sample_uri)
    has_error = any(
        d.severity == types.DiagnosticSeverity.Error for d in diagnostics
    )
    assert has_error == broken

    ranges = await client.text_document_folding_range_async(
        types.FoldingRangeParams(
            text_document=types.TextDocumentIdentifier(uri=sample_uri)
        )
    )
    assert ranges is not None
    assert list(ranges) == [
        types.FoldingRange(start_line=start, end_line=end)
        for start, end in [(1, 8), (2, 7), (3, 6)]
    ]
