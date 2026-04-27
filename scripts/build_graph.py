"""Build the federated knowledge graph from every branch SQLite DB.

Implements README §10:
1. Iterate every branch DB.
2. Materialize Brand/Model/Variant/Car/Customer/Branch/Technician/Part/
   ServiceRecord/Issue nodes and their relationships into a NetworkX MultiDiGraph.
3. Compute derived edges: Model SIMILAR_TO Model and Issue COMMON_FOR Model.
4. Persist as data/graph.gpickle (pickle of the MultiDiGraph).
"""
from __future__ import annotations

import os
import pickle
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.graph.builder import build_graph  # noqa: E402


def main() -> None:
    graph_path = Path(
        os.getenv("GRAPH_PATH", str(PROJECT_ROOT / "data" / "graph.gpickle"))
    )
    if not graph_path.is_absolute():
        graph_path = PROJECT_ROOT / graph_path

    g = build_graph()
    graph_path.parent.mkdir(parents=True, exist_ok=True)
    with open(graph_path, "wb") as f:
        pickle.dump(g, f)

    print(
        f"Graph built: {g.number_of_nodes()} nodes, {g.number_of_edges()} edges -> {graph_path}"
    )


if __name__ == "__main__":
    main()
