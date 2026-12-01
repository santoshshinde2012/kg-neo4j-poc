"""Who is asking, proven: tokens from the identity provider turned into a requester for the access rules.

The access rules (``kg_poc.docint.access``) know nothing about sign-in. This package checks a token, reads the user and
the groups from it, keeps group membership current when asked to, and maps the identity provider's group paths onto
the principals the source documents name. Network access lives in ``kg_poc.adapters.auth`` behind the ports here.
"""
