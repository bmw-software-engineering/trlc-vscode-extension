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
"""Line-based folding for TRLC and RSL documents."""

from collections.abc import Iterable

from lsprotocol.types import (
    TEXT_DOCUMENT_FOLDING_RANGE,
    FoldingRange,
    FoldingRangeParams,
)
from trlc.ast import Array_Aggregate
from trlc.lexer import Token

from ..server_protocol import ServerProtocol
from ..token_utils import path_from_uri, resolve_document_tokens

_CLOSERS = {"BRA": "KET", "C_BRA": "C_KET", "S_BRA": "S_KET"}
_CLOSING_KINDS = frozenset(_CLOSERS.values())


def _folding_ranges(
    tokens: Iterable[Token], *, is_trlc: bool
) -> list[FoldingRange]:
    ranges: list[FoldingRange] = []
    stack: list[tuple[str, int, bool]] = []
    previous_kind = None

    for token in tokens:
        kind = token.kind
        if kind == "COMMENT":
            continue
        line = token.location.line_no - 1
        if kind in _CLOSERS:
            # In RSL, brackets can also denote bounds, unions, or indexing.
            fold = kind == "C_BRA" or (
                kind == "S_BRA"
                and (
                    is_trlc
                    or previous_kind == "ASSIGN"
                    or isinstance(token.ast_link, Array_Aggregate)
                )
            )
            stack.append((_CLOSERS[kind], line, fold))
        elif kind in _CLOSING_KINDS:
            if stack and stack[-1][0] == kind:
                _, start, fold = stack.pop()
                if fold and start < line:
                    ranges.append(
                        FoldingRange(start_line=start, end_line=line)
                    )
            else:
                # Do not fold any open range across mismatched delimiters.
                stack.clear()
        elif kind == "STRING":
            end = line + token.location.text().count("\n")
            if line < end:
                ranges.append(FoldingRange(start_line=line, end_line=end))
        previous_kind = kind

    return _line_folds(ranges)


def _line_folds(ranges: list[FoldingRange]) -> list[FoldingRange]:
    # A line-only gutter has one control per start line. Prefer the outer fold.
    ends_by_start: dict[int, int] = {}
    for item in ranges:
        start, end = item.start_line, item.end_line
        ends_by_start[start] = max(end, ends_by_start.get(start, end))

    result = []
    for start, end in sorted(ends_by_start.items()):
        # If a sibling opens on this closing line, keep the line visible so
        # the sibling can be folded separately.
        if end in ends_by_start:
            end -= 1
        if start < end:
            result.append(FoldingRange(start_line=start, end_line=end))
    return result


def register(server: ServerProtocol) -> None:
    """Register the folding range handler on *server*."""

    @server.feature(TEXT_DOCUMENT_FOLDING_RANGE)
    def folding_range(ls, params: FoldingRangeParams) -> list[FoldingRange]:
        """Return complete multiline folds in the current document."""
        uri = params.text_document.uri
        path = path_from_uri(uri)
        resolved = resolve_document_tokens(ls, uri, path)
        if resolved is None:
            return []
        return _folding_ranges(resolved.tokens, is_trlc=path.endswith(".trlc"))
