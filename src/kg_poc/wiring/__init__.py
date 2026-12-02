"""Builders that turn settings and ports into services, one module per area.

Together with ``kg_poc.composition`` they are the only modules that name concrete adapters (the layer test in
``tests/unit/test_architecture.py`` checks it); the core packages see ports only.
"""
