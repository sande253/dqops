import re


def extract_base_url(url: str) -> str:
    """
    Extracts base url from the url provided in the argument.

    Fixes urls for the Python API client which expects a base url
    built from protocol, hostname, and a trailing slash.

    Parameters
    ----------
    url : str
        The url to extract base from.

    Returns
    -------
    str
        The base url with a trailing slash.
    """
    if not url:
        return "http://localhost:8888/"

    match = re.search(r"(^.+?[^/:]((?=[?/])|$))", url)
    if match:
        base_url = match.group()
    else:
        base_url = url.rstrip("/")

    if not base_url.endswith("/"):
        base_url = base_url + "/"

    return base_url
