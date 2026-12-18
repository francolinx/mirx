# Mac accessibility samples

These trees are **synthetic**: hand-built from the documented macOS Accessibility (AX) attribute
names (`AXRole`, `AXTitle`, `AXDescription`, `AXValue`, `AXChildren`) for the two allow-listed apps,
TextEdit and Calculator, and their save sheet.

Real trees recorded from windows the agent launched itself were planned for M01, but macOS
Accessibility is not granted to this Python on the Mac Mini yet (`AXIsProcessTrusted()` is False),
so no live tree could be recorded. Replace these files with recorded trees once Accessibility is
granted (see `docs/fleet/status/mac/STATUS.md`, Needs Franco).
