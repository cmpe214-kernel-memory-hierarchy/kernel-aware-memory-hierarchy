# PageRank CSR input format

`prepare_csr.py` converts a SNAP-style edge list into one compact binary file.

The file contains, in order:

1. `uint32 n`: number of vertices
2. `uint32 m`: number of directed edges
3. `int32 row_offsets[n + 1]`: incoming-neighbor row boundaries
4. `int32 col_indices[m]`: source vertex for each incoming edge
5. `int32 out_degree[n]`: outgoing degree of each source vertex

For destination vertex `v`, its incoming sources are:

```text
col_indices[row_offsets[v] : row_offsets[v + 1]]
```

The CUDA gather kernel uses `out_degree[source]` to normalize each contribution.
