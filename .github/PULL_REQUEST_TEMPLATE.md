## Summary

## Checks
- [ ] `make check` passes locally

## Tool-permission checklist
Complete for every tool added or changed. Write "none" if no tools changed.

| Tool | Class (read / write) |
| --- | --- |
| | |

- [ ] Each tool is classed read or write above
- [ ] All inputs are validated (types, ranges, allowed values)
- [ ] File access is confined to an allowed root; no path traversal
- [ ] Network use is justified here, or there is none
- [ ] Destructive actions require explicit confirmation
- [ ] No secrets in code, fixtures or logs
