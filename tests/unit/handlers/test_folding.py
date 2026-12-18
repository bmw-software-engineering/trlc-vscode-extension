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
"""Unit tests for folding over unparsed editor buffers."""

# pylint: disable=missing-function-docstring

from unittest.mock import Mock

from lsprotocol.types import (
    TEXT_DOCUMENT_FOLDING_RANGE,
    FoldingRange,
    FoldingRangeParams,
    TextDocumentIdentifier,
)

from server.handlers import folding


def _fold(fake_ls, filename, source):
    folding.register(fake_ls)
    fake_ls.workspace.get_text_document.side_effect = lambda _uri: Mock(
        source=source
    )
    return fake_ls.get_handler(TEXT_DOCUMENT_FOLDING_RANGE)(
        fake_ls,
        FoldingRangeParams(
            text_document=TextDocumentIdentifier(uri=f"file:///{filename}")
        ),
    )


def test_nested_folds_ignore_delimiters_inside_comments_and_strings(fake_ls):
    source = '''\
package Samples
section "Outer" {
    /* } ] { */
    section "Inner" {
        Item example {
            labels = [
                """
                } ]
                """,
                "["
            ]
        }
    }
}
'''
    assert _fold(fake_ls, "nested.trlc", source) == [
        FoldingRange(start_line=start, end_line=end)
        for start, end in [(1, 13), (3, 12), (4, 11), (5, 10), (6, 8)]
    ]


def test_rsl_bodies_and_array_values_but_not_array_bounds(fake_ls):
    source = """\
package Samples
enum Color {
    Red
}
tuple Pair {
    x Integer
    y Integer
}
type Item {
    colors Color [
        1 .. 3
    ] = [
        Color.Red
    ]
}
checks Item {
    len(colors) > 0, "colors cannot be empty"
}
"""
    assert _fold(fake_ls, "schema.rsl", source) == [
        FoldingRange(start_line=start, end_line=end)
        for start, end in [(1, 3), (4, 7), (8, 14), (11, 13), (15, 17)]
    ]


def test_mismatched_and_unclosed_delimiters_do_not_fabricate_folds(fake_ls):
    source = """\
package Samples
Item broken {
    labels = [
}
]
Item intact {
    labels = ["hello"]
}
Item unfinished {
    labels = [
"""
    assert _fold(fake_ls, "incomplete.trlc", source) == [
        FoldingRange(start_line=5, end_line=7)
    ]


def test_shared_lines_have_one_control_and_do_not_overlap(fake_ls):
    source = """\
package Samples
Item first { labels = [
    "one"
] } Item second {
    labels = ["two"]
}
"""
    assert _fold(fake_ls, "shared_lines.trlc", source) == [
        FoldingRange(start_line=1, end_line=2),
        FoldingRange(start_line=3, end_line=5),
    ]
