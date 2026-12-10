"""Account families; missing provider identifies an existing Christmas entry."""

CONF_PROVIDER = "provider"
CHRISTMAS = "advanced_christmas"
IQ = "noma_iq"


def is_iq(entry):
    return entry.data.get(CONF_PROVIDER, CHRISTMAS) == IQ
