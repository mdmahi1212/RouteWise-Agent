# Rules

- Preserve task requirements; keep implementation concise and dependencies minimal.
- Custom FIFO queue and binary min-heap; matrix-backed search state; no `heapq`, `dict`/`set`, `sorted`, or `.sort()` in algorithmic core.
- Four-way deterministic movement; destination-cell weighted cost; BFS minimizes steps, Dijkstra/A* weighted cost.
- Validate API input; fail safely on unreachable tasks; no unsafe raw HTML insertion.
- Update `progress.md` at milestones and before handing off.
