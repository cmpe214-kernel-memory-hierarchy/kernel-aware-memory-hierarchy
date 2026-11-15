# BFS Workload

This folder contains the BFS memory-trace generator, generated trace, and documentation for the Web-Google graph workload.

## Workload Description

Breadth-First Search (BFS) explores a graph level by level from a fixed starting vertex.

For this workload:

- Graph: Web-Google CSR graph
- Starting vertex: `0`
- Vertices: `875,713`
- Directed edges: `5,105,039`
- Vertices reached: `600,493`
- Edges examined: `3,874,199`
- BFS levels stored: `33`

The original CSR file stores incoming neighbors. The BFS generator reconstructs outgoing adjacency so that the traversal follows normal outgoing graph edges.

## Trace Generation

Generate the BFS trace from the repository root:

```bash
python3 workloads/bfs/gen_bfs_trace.py \
  --graph workloads/pagerank/web-Google.csrbin \
  --source 0 \
  --out workloads/bfs/bfs_web_google.npz
