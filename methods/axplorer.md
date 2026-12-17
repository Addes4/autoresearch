# Check an Axplorer graph offline

[Axplorer’s `square` problem](https://github.com/AxiomMath/axplorer/blob/3298b1afcefc04a3404d3d2b24cb3ccd1877c027/README.md#available-environments) asks how many edges a simple graph can have without a cycle of length four. Triangles are allowed. A four-cycle still counts when it has a diagonal.

The [independent checker](../tools/check_graph.py) uses Python 3.9 or later. It runs offline without Axplorer, model calls, GPUs or extra packages. Try a [synthetic five-cycle](../examples/axplorer/cycle5.csv) from the repository root.

```sh
python3 -I tools/check_graph.py examples/axplorer/cycle5.csv --vertices 5 --edges 5
```

Expect five edges, `c4_free` true and exit code 0. Change the claimed count to 6 to see the checker reject the claim with exit code 1.

## Export a candidate

Axplorer’s [`SquareDataPoint.calc_features`](https://github.com/AxiomMath/axplorer/blob/3298b1afcefc04a3404d3d2b24cb3ccd1877c027/src/envs/cycle.py#L32-L37) encodes the strict upper triangle of the adjacency matrix as comma-separated bits. For four vertices the order is `01, 02, 03, 12, 13, 23`, with each pair naming one possible edge. The file contains just the six bits separated by commas.

From a trusted run with the final `candidate` already in memory, refresh its features and save one row. Keep [serialized training data](https://github.com/AxiomMath/axplorer/blob/3298b1afcefc04a3404d3d2b24cb3ccd1877c027/src/datasets.py) out of the checker. Never load a third-party pickle to extract a graph.

```python
candidate.calc_features()
with open("candidate.csv", "x", encoding="ascii") as output:
    print(candidate.features, file=output)
```

Supply the planned order with `--vertices` and optionally the claimed score with `--edges`. The checker accepts 2 to 1,024 vertices. It counts the ones and looks for two distinct two-edge paths with the same endpoints. Such paths give a four-cycle. On failure, `cycle` lists its four zero-based vertices in order when one exists. Exit code 1 indicates a four-cycle or count mismatch. Malformed input returns 2.

A passing graph gives a lower bound on the maximum. The check covers the exported graph only. It cannot certify optimality, novelty or the relationship between the export and a training run.
