class BaumeisterError(Exception):
    """An error with a message meant for the person who ran the command.

    The CLI turns any of these into one line on stderr and exit code 1. Library code raises
    and never prints.
    """
