"""Shorter rows in Brave's vertical tab strip, applied to the patched copy.

Row height and gap are compiled into Brave's layout code. Brave also hides the
favicon and close button on a tab shorter than its standard height, so that
check is removed too. Each place is found by the instructions around it and must
occur exactly once; otherwise nothing changes and rows keep Brave's spacing.
"""
import re

ROW_HEIGHT = 26  # Brave: 32
ROW_GAP = 4      # same as Brave; kept adjustable

# (name, pattern, replacement). Group 1 of each pattern is the bytes replaced.
# Patterns pin the instructions and leave register choices, REX prefixes and the
# layout-constant number open: the compiler reassigns registers and Chromium renumbers
# its constants between Brave releases, while the shape of the code stays.
REX = rb'[\x40-\x4f]?'
EDITS = (
    # mov %reg,%eax; add $32,%eax; mov $INT_MAX,%reg; jo +3; mov %eax,%reg
    ('height', rb'' + REX + rb'\x89[\xc0-\xff]\x83\xc0(\x20)\x41[\xb8-\xbf]\xff\xff\xff\x7f\x70\x03\x41\x89[\xc0-\xc7]',
     bytes([ROW_HEIGHT])),
    # cmpl $0,0x10(%reg); lea 4(%a,%b),%eax; cmovne; add $0x48,%reg
    ('gap', REX + rb'\x83[\x78-\x7f]\x10\x00' + REX + rb'\x8d\x44.(\x04)' + REX + rb'\x0f\x45.' + REX + rb'\x83[\xc0-\xc7]\x48',
     bytes([ROW_GAP])),
    # GetLayoutConstant(kTabHeight); cmp; jl <skip icons>: drop the jl
    ('icons', rb'\xbf[\x20-\x60]\x00\x00\x00\xe8.{4}' + REX + rb'\x39[\xc0-\xff](\x0f\x8c.{4})\x48\x8b[\x80-\xbf].{2}\x00\x00\x48\x85[\xc0-\xff]',
     b'\x90' * 6),
)


def apply(data):
    """Edit a writable executable image; return the names that could not be found.

    All or nothing: short rows without the icon edit would lose the favicons.
    """
    found, missing = [], []
    for name, pattern, replacement in EDITS:
        matches = list(re.finditer(pattern, data, re.DOTALL))
        if len(matches) == 1:
            found.append((matches[0].span(1), replacement))
        else:
            missing.append(name)
    if not missing:
        for (start, end), replacement in found:
            data[start:end] = replacement
    return missing
