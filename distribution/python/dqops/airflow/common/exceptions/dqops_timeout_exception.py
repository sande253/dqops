try:
    from airflow.exceptions import AirflowException
except ImportError:
    AirflowException = Exception


class DqopsTimeoutException(AirflowException):
    """
    Exception used in airflow to mark status of task execution as Failed.
    The exception informs that the response from DQOps api has timed out.
    """

    def __init__(self) -> None:
        error_message: str = "DQOps' job has timed out!"
        super().__init__(error_message)
