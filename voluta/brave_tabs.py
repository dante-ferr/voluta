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
EDITS = (
    # mov -0x30(%rbp),%rsi; mov %esi,%eax; add $32,%eax; mov $INT_MAX,%r15d; jo
    ('height', rb'\x48\x8b\x75\xd0\x89\xf0\x83\xc0(\x20)\x41\xbf\xff\xff\xff\x7f\x70\x03\x41\x89\xc7',
     bytes([ROW_HEIGHT])),
    # cmpl $0,0x10(%rdi); lea 4(%rsi,%r15),%eax; cmovne %esi,%eax; add $0x48,%rdi
    ('gap', rb'\x83\x7f\x10\x00\x42\x8d\x44\x3e(\x04)\x0f\x45\xc6\x48\x83\xc7\x48',
     bytes([ROW_GAP])),
    # GetLayoutConstant(kTabHeight); cmp %eax,%r15d; jl <skip icons>: drop the jl
    ('icons', rb'\xbf\x2a\x00\x00\x00\xe8.{4}\x41\x39\xc7(\x0f\x8c.{4})\x48\x8b\x8b.{2}\x00\x00\x48\x85\xc9',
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
