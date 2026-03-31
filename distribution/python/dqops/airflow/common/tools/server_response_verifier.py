import json
import logging
from http import HTTPStatus

from dqops.airflow.common.exceptions.dqops_empty_response_exception import (
    DqopsEmptyResponseException,
)
from dqops.airflow.common.exceptions.dqops_internal_server_error_exception import (
    DqopsInternalServerErrorException,
)
from dqops.client.types import Response


def verify_server_response_correctness(response: Response) -> None:
    """
    Verifies that the DQOps server response is valid.

    Parameters
    ----------
    response : Response
        The HTTP response object from the DQOps API call.

    Raises
    ------
    DqopsInternalServerErrorException
        When the server returns HTTP 500.
    DqopsEmptyResponseException
        When the server returns an empty response body.
    """
    if response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR:
        logging.error(json.loads(response.content.decode("utf-8")))
        raise DqopsInternalServerErrorException()

    # When timeout is too short, returned object is empty
    if response.content.decode("utf-8") == "":
        raise DqopsEmptyResponseException()
