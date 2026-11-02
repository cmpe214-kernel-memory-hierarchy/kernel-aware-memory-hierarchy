# Running PageRank on the real CSR graph

Upload `pagerank_csr.cu` and `web-Google.csrbin` to Colab, then run:

```bash
!nvcc -O2 -std=c++14 pagerank_csr.cu -o pagerank_csr
!./pagerank_csr web-Google.csrbin
```

The output should report 875713 vertices, 5105039 edges, and a rank mass close
to 1.0. Small floating-point differences are expected because dangling mass is
computed with `atomicAdd`.
