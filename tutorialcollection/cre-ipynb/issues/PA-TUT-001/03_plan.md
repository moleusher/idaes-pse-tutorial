# TUT-001 — Plan

## Implementation

### New markdown cell (insert after cell b2570885)
```markdown
## 4a. Flowsheet Topology Visualization

The flowsheet topology can be visualized programmatically using `networkx`...

> **Note on Interactive Visualization**: For an interactive 3D flowsheet view, install `idaes_ui` and call `m.fs.visualize()`...
```

### New code cell (insert after new markdown cell)
```python
import networkx as nx

# Build directed graph
G = nx.DiGraph(name="CSTR+PFR Series Flowsheet")
G.add_node("Feed", pos=(0, 1))
G.add_node("CSTR", pos=(1, 1))  
G.add_node("Mixer", pos=(2, 1))
G.add_node("PFR", pos=(3, 1))
G.add_node("B Inj", pos=(2, 2))  # side injection

# Edges with stream data
feeda = FEED["A"]; feedb = FEED["B"]
G.add_edge("Feed", "CSTR", label=f"Feed\nA={feeda:.1f}, B={feedb:.1f} mol/s\nT={T_FEED} K")
# ... etc.

# Draw
fig, ax = plt.subplots(figsize=(10, 4))
pos = nx.get_node_attributes(G, 'pos')
nx.draw_networkx_nodes(G, pos, node_color=['lightgreen','lightblue','lightyellow','lightcoral','lightgray'], 
                       node_size=3000, ax=ax)
nx.draw_networkx_labels(G, pos, font_size=10, font_weight='bold', ax=ax)
nx.draw_networkx_edges(G, pos, edge_color='gray', arrows=True, arrowsize=20, width=2, ax=ax)
edge_labels = {(u,v): d['label'] for u,v,d in G.edges(data=True)}
nx.draw_networkx_edge_labels(G, pos, edge_labels=edge_labels, font_size=8, ax=ax)
ax.set_title("CSTR + PFR In-Series Flowsheet Topology", fontsize=14, fontweight='bold')
ax.axis('off')
plt.tight_layout()
plt.show()
```

## Files changed
1. `idaes_examples/cstrpfrinseries/ipynb/propenedimer.ipynb` — 2 new cells inserted after Section 4 code cell (b2570885)

## Anti-False-Completion checks
1. `ls` notebook exists
2. `wc -l` notebook > 900 lines
3. New cells present and non-empty
4. Output at location path (propenedimer.ipynb)
5. Will close via gh after verify
