def extract_pk(href):
    """Return the pk from a Pulp API href.

    Functional tests run outside of Django, so they can't import ``pulpcore.plugin.util``, which
    loads Django models on import.
    """
    return href.rstrip("/").split("/")[-1]
