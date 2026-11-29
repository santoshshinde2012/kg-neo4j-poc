"""The document-intelligence layer: the two companion articles' model, built beside the appliance-manual slice.

Every file becomes typed blocks with provenance, then sections, chunks and artifacts (tables, figures, forms) in
reading order. Nothing here imports Neo4j or an adapter; stores are reached through the ports in ``ports.py``.
"""
