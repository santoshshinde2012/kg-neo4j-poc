"""The HTTP API: questions over the corpus for callers that send a Keycloak access token.

Every request is checked on its own: the bearer token is validated locally, the user's groups are mapped (and read
live when ``KG_MEMBERSHIP=live``), and the same access guard as the command line decides what may be read. Nothing
about one request is kept for the next.
"""
